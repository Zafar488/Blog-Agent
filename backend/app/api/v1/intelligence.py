from __future__ import annotations

import hashlib
import re
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import get_db
from app.models.content import Article, ArticleVersion
from app.models.intelligence import BrandProfile, DocumentChunk, KnowledgeDocument
from app.models.user import Profile
from app.services.rbac import get_current_user, require_workspace_member

router = APIRouter(prefix="/api/v1/workspaces/{workspace_id}", tags=["intelligence"])

ALLOWED_DOC_EXTS = {".txt", ".md", ".csv", ".pdf", ".docx"}


class BrandProfileCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    description: str = ""
    industry: str = ""
    target_audience: str = ""
    tone: str = "authoritative"
    preferred_vocabulary: List[str] = Field(default_factory=list)
    forbidden_terms: List[str] = Field(default_factory=list)
    language: str = "en"


class KnowledgeQueryRequest(BaseModel):
    query: str = Field(min_length=2, max_length=500)
    top_k: int = Field(default=5, ge=1, le=20)


def _chunk_text(text: str, chunk_size: int = 800, overlap: int = 100) -> List[str]:
    clean = re.sub(r"\s+", " ", text).strip()
    if not clean:
        return []
    chunks: List[str] = []
    start = 0
    while start < len(clean):
        end = min(len(clean), start + chunk_size)
        chunks.append(clean[start:end])
        if end == len(clean):
            break
        start = max(0, end - overlap)
    return chunks


@router.post("/knowledge/documents", status_code=status.HTTP_201_CREATED)
async def upload_knowledge_document(
    workspace_id: str,
    file: UploadFile = File(...),
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_member(workspace_id, user, db, min_role="writer")
    filename = file.filename or "document.txt"
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_DOC_EXTS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unsupported file type: {ext}")

    raw_bytes = await file.read()
    if len(raw_bytes) > get_settings().max_upload_bytes:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="File exceeds size limit")

    content_hash = hashlib.sha256(raw_bytes).hexdigest()
    existing = (
        db.query(KnowledgeDocument)
        .filter(KnowledgeDocument.workspace_id == workspace_id, KnowledgeDocument.content_hash == content_hash)
        .first()
    )
    if existing:
        return {"id": existing.id, "title": existing.title, "deduplicated": True}

    text = raw_bytes.decode("utf-8", errors="replace")
    doc = KnowledgeDocument(
        workspace_id=workspace_id,
        title=filename,
        source_type=ext.lstrip("."),
        content_hash=content_hash,
    )
    db.add(doc)
    db.flush()

    chunks = _chunk_text(text)
    for idx, ch in enumerate(chunks):
        db.add(
            DocumentChunk(
                workspace_id=workspace_id,
                document_id=doc.id,
                chunk_index=idx,
                content=ch,
                metadata_json={"source_title": filename, "chunk_index": idx},
            )
        )
    db.commit()
    return {"id": doc.id, "title": doc.title, "chunks": len(chunks), "deduplicated": False}


@router.post("/knowledge/search")
def search_knowledge_base(
    workspace_id: str,
    payload: KnowledgeQueryRequest,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_member(workspace_id, user, db, min_role="viewer")
    terms = set(re.findall(r"[a-z0-9]+", payload.query.lower()))
    chunks = db.query(DocumentChunk).filter(DocumentChunk.workspace_id == workspace_id).all()
    scored = []
    for ch in chunks:
        ch_terms = set(re.findall(r"[a-z0-9]+", ch.content.lower()))
        score = len(terms & ch_terms) / max(len(terms), 1)
        if score > 0:
            scored.append((score, ch))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [
        {
            "document_id": ch.document_id,
            "chunk_index": ch.chunk_index,
            "score": round(sc, 3),
            "content": ch.content,
            "metadata": ch.metadata_json,
        }
        for sc, ch in scored[: payload.top_k]
    ]


@router.post("/brand-profiles", status_code=status.HTTP_201_CREATED)
def create_brand_profile(
    workspace_id: str,
    payload: BrandProfileCreate,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_member(workspace_id, user, db, min_role="editor")
    bp = BrandProfile(
        workspace_id=workspace_id,
        name=payload.name,
        description=payload.description,
        industry=payload.industry,
        target_audience=payload.target_audience,
        tone=payload.tone,
        preferred_vocabulary=payload.preferred_vocabulary,
        forbidden_terms=payload.forbidden_terms,
        language=payload.language,
    )
    db.add(bp)
    db.commit()
    return {"id": bp.id, "name": bp.name, "tone": bp.tone}


@router.get("/brand-profiles")
def list_brand_profiles(
    workspace_id: str,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_member(workspace_id, user, db, min_role="viewer")
    items = db.query(BrandProfile).filter(BrandProfile.workspace_id == workspace_id).all()
    return [
        {
            "id": b.id,
            "name": b.name,
            "tone": b.tone,
            "industry": b.industry,
            "forbidden_terms": b.forbidden_terms,
        }
        for b in items
    ]


@router.post("/articles/{article_id}/repurpose")
def repurpose_article(
    workspace_id: str,
    article_id: str,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_workspace_member(workspace_id, user, db, min_role="writer")
    art = db.query(Article).filter(Article.id == article_id, Article.workspace_id == workspace_id).first()
    if not art:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Article not found")
    ver = db.get(ArticleVersion, art.current_version_id) if art.current_version_id else None
    md = ver.markdown_content if ver else ""
    summary = " ".join(md.split()[:60])
    return {
        "article_id": art.id,
        "linkedin_post": f"{art.title}\n\n{summary}...",
        "x_thread": [f"1/ {art.title}", f"2/ {summary[:220]}"],
        "executive_summary": summary,
    }
