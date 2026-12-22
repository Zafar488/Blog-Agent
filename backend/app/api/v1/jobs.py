from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database.session import get_db, get_session_factory
from app.models.content import Article, ArticleVersion
from app.models.user import Profile
from app.models.workflow import GenerationJob, QualityReport, SeoReport, WorkflowEvent
from app.providers.router import ProviderRegistry
from app.services.quota import reserve_quota
from app.services.rbac import get_current_user, require_workspace_member
from app.workflows.article_graph import build_article_graph

router = APIRouter(prefix="/api/v1/workspaces/{workspace_id}/jobs", tags=["jobs"])


class CreateJobRequest(BaseModel):
    article_id: Optional[str] = None
    topic: str = Field(min_length=3, max_length=500)
    as_of: str = Field(default="2026-12-20")
    mode: str = Field(default="standard", pattern="^(quick|standard|deep_research|custom)$")
    quality_profile: str = Field(default="balanced", pattern="^(low_cost|balanced|high_quality)$")
    idempotency_key: Optional[str] = Field(default=None, max_length=128)
    cost_limit_usd: Optional[float] = Field(default=None, ge=0.0)


def _run_job_background(job_id: str, registry: Optional[ProviderRegistry] = None) -> None:
    SessionLocal = get_session_factory()
    db = SessionLocal()
    seq = 0
    try:
        job = db.get(GenerationJob, job_id)
        if not job or job.status == "cancelled":
            return
        job.status = "running"
        job.started_at = datetime.now(timezone.utc)
        db.commit()

        art = db.get(Article, job.article_id)
        ver_id = art.current_version_id if art and art.current_version_id else "v1"

        def emit_event(stage: str, event_type: str, payload: Dict[str, Any]) -> None:
            nonlocal seq
            seq += 1
            ev = WorkflowEvent(
                workspace_id=job.workspace_id,
                job_id=job.id,
                sequence_num=seq,
                event_type=event_type,
                stage=stage,
                payload_json=payload,
            )
            db.add(ev)
            job.current_stage = stage
            db.commit()

        def is_cancelled() -> bool:
            db.refresh(job)
            return job.status == "cancelled"

        graph = build_article_graph(registry=registry, emit_event=emit_event, is_cancelled=is_cancelled)
        cfg = job.config_json or {}
        final_state = graph.invoke(
            {
                "job_id": job.id,
                "workspace_id": job.workspace_id,
                "article_id": job.article_id,
                "version_id": ver_id,
                "topic": cfg.get("topic", art.topic if art else ""),
                "as_of": cfg.get("as_of", "2026-12-20"),
                "mode": job.mode,
                "quality_profile": cfg.get("quality_profile", "balanced"),
                "cost_limit_usd": job.cost_limit_usd,
                "tokens_used": 0,
                "estimated_cost_usd": 0.0,
                "sections": [],
                "warnings": [],
            }
        )

        if art:
            final_md = final_state.get("final_md", "")
            ver = db.get(ArticleVersion, ver_id) if ver_id != "v1" else None
            if ver:
                ver.markdown_content = final_md
            art.word_count = len(final_md.split())
            qrep = final_state.get("quality_report") or {}
            art.quality_score = qrep.get("total_score")
            art.status = "review_required"

            if qrep:
                db.add(
                    QualityReport(
                        workspace_id=job.workspace_id,
                        article_id=art.id,
                        total_score=int(qrep.get("total_score", 0)),
                        rubric_json=qrep,
                        findings_json=qrep.get("categories", []),
                    )
                )
            seo = final_state.get("seo_report") or {}
            if seo:
                db.add(
                    SeoReport(
                        workspace_id=job.workspace_id,
                        article_id=art.id,
                        seo_title=seo.get("seo_title", ""),
                        meta_description=seo.get("meta_description", ""),
                        slug=seo.get("url_slug", ""),
                        schema_json=seo.get("article_schema_ld", {}),
                    )
                )

        job.tokens_used = int(final_state.get("tokens_used") or 0)
        job.estimated_cost_usd = float(final_state.get("estimated_cost_usd") or 0.0)
        job.status = "completed"
        job.current_stage = "completed"
        job.completed_at = datetime.now(timezone.utc)
        emit_event("completed", "job_completed", {"tokens_used": job.tokens_used, "cost_usd": job.estimated_cost_usd})
        db.commit()
    except Exception as exc:
        db.rollback()
        job = db.get(GenerationJob, job_id)
        if job and job.status != "cancelled":
            job.status = "failed"
            job.error_message = str(exc)
            seq += 1
            db.add(
                WorkflowEvent(
                    workspace_id=job.workspace_id,
                    job_id=job.id,
                    sequence_num=seq,
                    event_type="job_failed",
                    stage=job.current_stage,
                    payload_json={"error": str(exc)},
                )
            )
            db.commit()
    finally:
        db.close()


@router.post("", status_code=status.HTTP_202_ACCEPTED)
def create_generation_job(
    workspace_id: str,
    payload: CreateJobRequest,
    background_tasks: BackgroundTasks,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_member(workspace_id, user, db, min_role="writer")
    idem_key = payload.idempotency_key or uuid.uuid4().hex

    existing = (
        db.query(GenerationJob)
        .filter(
            GenerationJob.workspace_id == workspace_id,
            GenerationJob.idempotency_key == idem_key,
        )
        .first()
    )
    if existing:
        return {
            "id": existing.id,
            "article_id": existing.article_id,
            "status": existing.status,
            "idempotency_key": existing.idempotency_key,
            "deduplicated": True,
        }

    reserve_quota(db, workspace_id, "articles", 1)

    article_id = payload.article_id
    if not article_id:
        art = Article(
            workspace_id=workspace_id,
            created_by_id=user.id,
            title=payload.topic[:200],
            slug=f"art-{uuid.uuid4().hex[:8]}",
            topic=payload.topic,
            status="generating",
            generation_mode=payload.mode,
        )
        db.add(art)
        db.flush()
        ver = ArticleVersion(
            workspace_id=workspace_id,
            article_id=art.id,
            version_number=1,
            markdown_content="",
            created_by_id=user.id,
        )
        db.add(ver)
        db.flush()
        art.current_version_id = ver.id
        article_id = art.id

    job = GenerationJob(
        workspace_id=workspace_id,
        article_id=article_id,
        created_by_id=user.id,
        idempotency_key=idem_key,
        mode=payload.mode,
        status="queued",
        current_stage="queued",
        cost_limit_usd=payload.cost_limit_usd,
        config_json={
            "topic": payload.topic,
            "as_of": payload.as_of,
            "quality_profile": payload.quality_profile,
        },
    )
    db.add(job)
    db.commit()

    background_tasks.add_task(_run_job_background, job.id)
    return {
        "id": job.id,
        "article_id": job.article_id,
        "status": job.status,
        "idempotency_key": job.idempotency_key,
        "deduplicated": False,
    }


@router.get("/{job_id}")
def get_job(
    workspace_id: str,
    job_id: str,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_member(workspace_id, user, db, min_role="viewer")
    job = db.query(GenerationJob).filter(GenerationJob.id == job_id, GenerationJob.workspace_id == workspace_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return {
        "id": job.id,
        "article_id": job.article_id,
        "status": job.status,
        "current_stage": job.current_stage,
        "tokens_used": job.tokens_used,
        "estimated_cost_usd": job.estimated_cost_usd,
        "error_message": job.error_message,
    }


@router.post("/{job_id}/cancel")
def cancel_job(
    workspace_id: str,
    job_id: str,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_member(workspace_id, user, db, min_role="writer")
    job = db.query(GenerationJob).filter(GenerationJob.id == job_id, GenerationJob.workspace_id == workspace_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    if job.status in ("completed", "failed", "cancelled"):
        return {"id": job.id, "status": job.status}
    job.status = "cancelled"
    db.commit()
    return {"id": job.id, "status": "cancelled"}


@router.get("/{job_id}/events")
def stream_job_events(
    workspace_id: str,
    job_id: str,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Replay persisted workflow events over SSE without restarting the graph."""
    require_workspace_member(workspace_id, user, db, min_role="viewer")
    job = db.query(GenerationJob).filter(GenerationJob.id == job_id, GenerationJob.workspace_id == workspace_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")

    events = (
        db.query(WorkflowEvent)
        .filter(WorkflowEvent.job_id == job_id, WorkflowEvent.workspace_id == workspace_id)
        .order_by(WorkflowEvent.sequence_num.asc())
        .all()
    )

    def _iter():
        for ev in events:
            data = json.dumps({"seq": ev.sequence_num, "stage": ev.stage, "type": ev.event_type, "payload": ev.payload_json})
            yield f"id: {ev.sequence_num}\nevent: {ev.event_type}\ndata: {data}\n\n"
        yield f"event: status\ndata: {json.dumps({'status': job.status, 'stage': job.current_stage})}\n\n"

    return StreamingResponse(_iter(), media_type="text/event-stream")
