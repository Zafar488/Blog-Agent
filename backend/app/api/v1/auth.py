from __future__ import annotations

import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.database.session import get_db
from app.models.billing import Subscription
from app.models.user import Invitation, Profile, Workspace, WorkspaceMember
from app.services.rbac import get_current_user, require_workspace_member

router = APIRouter(prefix="/api/v1", tags=["auth"])


EmailField = Annotated[str, Field(min_length=5, max_length=320, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]


class RegisterRequest(BaseModel):
    email: EmailField
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(default="", max_length=200)
    workspace_name: str = Field(default="My Workspace", max_length=200)


class LoginRequest(BaseModel):
    email: EmailField
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    email: str
    default_workspace_id: Optional[str] = None


class WorkspaceCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    timezone: str = "UTC"


class InviteRequest(BaseModel):
    email: EmailField
    role: str = Field(default="writer", pattern="^(admin|editor|writer|reviewer|viewer)$")


from typing import Optional


def _slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9-]+", "-", name.lower().strip()).strip("-")
    return f"{s or 'ws'}-{secrets.token_hex(3)}"


@router.post("/auth/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    existing = db.query(Profile).filter(Profile.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    user = Profile(
        email=payload.email.lower(),
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        email_verified=False,
    )
    db.add(user)
    db.flush()

    ws = Workspace(
        name=payload.workspace_name,
        slug=_slugify(payload.workspace_name),
        owner_id=user.id,
        plan_tier="free",
    )
    db.add(ws)
    db.flush()

    db.add(WorkspaceMember(workspace_id=ws.id, user_id=user.id, role="owner"))
    db.add(Subscription(workspace_id=ws.id, plan_tier="free", status="active"))
    db.commit()

    token = create_access_token(user.id, extra={"email": user.email})
    return TokenResponse(
        access_token=token,
        user_id=user.id,
        email=user.email,
        default_workspace_id=ws.id,
    )


@router.post("/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(Profile).filter(Profile.email == payload.email.lower()).first()
    if not user or not user.password_hash or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    membership = (
        db.query(WorkspaceMember)
        .filter(WorkspaceMember.user_id == user.id, WorkspaceMember.is_active.is_(True))
        .first()
    )
    token = create_access_token(user.id, extra={"email": user.email})
    return TokenResponse(
        access_token=token,
        user_id=user.id,
        email=user.email,
        default_workspace_id=membership.workspace_id if membership else None,
    )


@router.get("/auth/me")
def me(user: Profile = Depends(get_current_user), db: Session = Depends(get_db)):
    memberships = (
        db.query(WorkspaceMember)
        .filter(WorkspaceMember.user_id == user.id, WorkspaceMember.is_active.is_(True))
        .all()
    )
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "workspaces": [{"workspace_id": m.workspace_id, "role": m.role} for m in memberships],
    }


@router.post("/workspaces", status_code=status.HTTP_201_CREATED)
def create_workspace(
    payload: WorkspaceCreateRequest,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ws = Workspace(name=payload.name, slug=_slugify(payload.name), owner_id=user.id, timezone=payload.timezone)
    db.add(ws)
    db.flush()
    db.add(WorkspaceMember(workspace_id=ws.id, user_id=user.id, role="owner"))
    db.add(Subscription(workspace_id=ws.id, plan_tier="free", status="active"))
    db.commit()
    return {"id": ws.id, "name": ws.name, "slug": ws.slug, "plan_tier": ws.plan_tier}


@router.get("/workspaces")
def list_workspaces(user: Profile = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Workspace, WorkspaceMember.role)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .filter(WorkspaceMember.user_id == user.id, WorkspaceMember.is_active.is_(True))
        .all()
    )
    return [
        {"id": ws.id, "name": ws.name, "slug": ws.slug, "plan_tier": ws.plan_tier, "role": role}
        for ws, role in rows
    ]


@router.post("/workspaces/{workspace_id}/members/invite", status_code=status.HTTP_201_CREATED)
def invite_member(
    workspace_id: str,
    payload: InviteRequest,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_member(workspace_id, user, db, min_role="admin")
    inv = Invitation(
        workspace_id=workspace_id,
        email=payload.email.lower(),
        role=payload.role,
        token=secrets.token_urlsafe(32),
        invited_by_id=user.id,
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )
    db.add(inv)
    db.commit()
    return {"id": inv.id, "email": inv.email, "role": inv.role, "expires_at": inv.expires_at}
