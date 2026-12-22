from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base, TimestampMixin, new_uuid


class GenerationJob(Base, TimestampMixin):
    __tablename__ = "generation_jobs"
    __table_args__ = (
        UniqueConstraint("workspace_id", "idempotency_key", name="uq_job_idempotency"),
        Index("ix_jobs_ws_status", "workspace_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    workspace_id: Mapped[str] = mapped_column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    article_id: Mapped[str] = mapped_column(String(36), ForeignKey("articles.id", ondelete="CASCADE"), nullable=False, index=True)
    created_by_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)

    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    mode: Mapped[str] = mapped_column(String(32), default="standard", nullable=False)  # quick|standard|deep_research|custom
    status: Mapped[str] = mapped_column(String(32), default="queued", nullable=False)  # queued|running|waiting_approval|completed|failed|cancelled
    current_stage: Mapped[str] = mapped_column(String(64), default="queued", nullable=False)
    checkpoint_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    config_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)

    tokens_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    cost_limit_usd: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class WorkflowEvent(Base, TimestampMixin):
    __tablename__ = "workflow_events"
    __table_args__ = (Index("ix_wf_events_job_seq", "job_id", "sequence_num"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    workspace_id: Mapped[str] = mapped_column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id: Mapped[str] = mapped_column(String(36), ForeignKey("generation_jobs.id", ondelete="CASCADE"), nullable=False)
    sequence_num: Mapped[int] = mapped_column(Integer, nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    stage: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class ResearchSource(Base, TimestampMixin):
    __tablename__ = "research_sources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    workspace_id: Mapped[str] = mapped_column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    article_id: Mapped[str] = mapped_column(String(36), ForeignKey("articles.id", ondelete="CASCADE"), nullable=False, index=True)
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    canonical_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    domain: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    title: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    published_at: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    quality_score: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)


class EvidencePassage(Base, TimestampMixin):
    __tablename__ = "evidence_passages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    workspace_id: Mapped[str] = mapped_column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    source_id: Mapped[str] = mapped_column(String(36), ForeignKey("research_sources.id", ondelete="CASCADE"), nullable=False, index=True)
    excerpt: Mapped[str] = mapped_column(Text, nullable=False)


class FactualClaim(Base, TimestampMixin):
    __tablename__ = "factual_claims"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    workspace_id: Mapped[str] = mapped_column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    article_id: Mapped[str] = mapped_column(String(36), ForeignKey("articles.id", ondelete="CASCADE"), nullable=False, index=True)
    claim_text: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)  # supported|partially_supported|unsupported|contradicted|requires_human_review
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class ClaimEvidence(Base, TimestampMixin):
    __tablename__ = "claim_evidence"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    claim_id: Mapped[str] = mapped_column(String(36), ForeignKey("factual_claims.id", ondelete="CASCADE"), nullable=False, index=True)
    evidence_id: Mapped[str] = mapped_column(String(36), ForeignKey("evidence_passages.id", ondelete="CASCADE"), nullable=False)


class Keyword(Base, TimestampMixin):
    __tablename__ = "keywords"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    workspace_id: Mapped[str] = mapped_column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    article_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("articles.id", ondelete="CASCADE"), nullable=True, index=True)
    term: Mapped[str] = mapped_column(String(255), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), default="secondary", nullable=False)  # primary|secondary|long_tail|entity
    intent: Mapped[str] = mapped_column(String(64), default="informational", nullable=False)
    metrics_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)


class SeoReport(Base, TimestampMixin):
    __tablename__ = "seo_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    workspace_id: Mapped[str] = mapped_column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    article_id: Mapped[str] = mapped_column(String(36), ForeignKey("articles.id", ondelete="CASCADE"), nullable=False, index=True)
    seo_title: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    meta_description: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    slug: Mapped[str] = mapped_column(String(250), default="", nullable=False)
    schema_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    recommendations_json: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)


class QualityReport(Base, TimestampMixin):
    __tablename__ = "quality_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    workspace_id: Mapped[str] = mapped_column(String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    article_id: Mapped[str] = mapped_column(String(36), ForeignKey("articles.id", ondelete="CASCADE"), nullable=False, index=True)
    total_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rubric_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    findings_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    label: Mapped[str] = mapped_column(String(120), default="Internal Editorial Assessment", nullable=False)
