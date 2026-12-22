from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class IntentAnalysis(BaseModel):
    topic: str
    search_intent: Literal["informational", "commercial", "transactional", "navigational"] = "informational"
    target_audience: str = "Technical professionals"
    content_category: str = "guide"
    technical_difficulty: Literal["beginner", "intermediate", "advanced"] = "intermediate"
    language: str = "en"
    geo_location: str = "global"
    freshness_mode: Literal["closed_book", "hybrid", "open_book"] = "hybrid"
    writing_tone: str = "authoritative"
    commercial_intent: Literal["none", "low", "medium", "high"] = "low"
    content_objective: str = ""


class ResearchPlan(BaseModel):
    research_questions: List[str] = Field(default_factory=list)
    search_queries: List[str] = Field(default_factory=list)
    subtopics: List[str] = Field(default_factory=list)
    recency_days: int = 45
    max_results_per_query: int = 5


class EvidenceItem(BaseModel):
    id: str = ""
    title: str
    url: str
    canonical_url: str = ""
    domain: str = ""
    published_at: Optional[str] = None
    snippet: str = ""
    quality_score: float = 0.5


class CompetitorGapReport(BaseModel):
    analyzed_urls: List[str] = Field(default_factory=list)
    common_headings: List[str] = Field(default_factory=list)
    missing_subtopics: List[str] = Field(default_factory=list)
    frequently_asked_questions: List[str] = Field(default_factory=list)
    differentiation_angles: List[str] = Field(default_factory=list)


class KeywordIntelligence(BaseModel):
    primary_keyword: str
    secondary_keywords: List[str] = Field(default_factory=list)
    long_tail_keywords: List[str] = Field(default_factory=list)
    semantic_entities: List[str] = Field(default_factory=list)
    related_questions: List[str] = Field(default_factory=list)
    metrics_available: bool = False
    metrics_note: str = "Search volume and difficulty metrics unavailable (no licensed keyword provider configured)."


class OutlineSection(BaseModel):
    id: int
    title: str
    goal: str
    bullets: List[str] = Field(min_length=2, max_length=6)
    target_words: int = Field(default=250, ge=80, le=1200)
    requires_research: bool = False
    requires_citations: bool = False
    requires_code: bool = False


class ContentBrief(BaseModel):
    blog_title: str
    unique_angle: str = ""
    audience: str
    tone: str
    blog_kind: Literal["explainer", "tutorial", "news_roundup", "comparison", "system_design"] = "explainer"
    cta_strategy: str = ""
    faq_suggestions: List[str] = Field(default_factory=list)
    sections: List[OutlineSection] = Field(default_factory=list)


class FactualClaimResult(BaseModel):
    claim_text: str
    status: Literal[
        "supported",
        "partially_supported",
        "unsupported",
        "contradicted",
        "requires_human_review",
    ]
    evidence_url: Optional[str] = None
    supporting_excerpt: str = ""
    explanation: str = ""


class SeoOptimizationResult(BaseModel):
    seo_title: str
    meta_description: str
    url_slug: str
    open_graph: Dict[str, str] = Field(default_factory=dict)
    internal_link_suggestions: List[str] = Field(default_factory=list)
    external_link_suggestions: List[str] = Field(default_factory=list)
    article_schema_ld: Dict[str, Any] = Field(default_factory=dict)
    faq_schema_ld: Optional[Dict[str, Any]] = None


class OriginalityResult(BaseModel):
    max_ngram_similarity: float = 0.0
    repeated_paragraphs: List[str] = Field(default_factory=list)
    matching_passages: List[Dict[str, Any]] = Field(default_factory=list)
    comparison_corpus_note: str = "Compared against retrieved research snippets and internal article paragraphs only."
    passed: bool = True


class QualityCategoryScore(BaseModel):
    category: str
    score: int
    max_score: int
    passed_checks: List[str] = Field(default_factory=list)
    failed_checks: List[str] = Field(default_factory=list)


class QualityRubricResult(BaseModel):
    label: str = "Internal Editorial Assessment"
    total_score: int
    blocking_issues: List[str] = Field(default_factory=list)
    categories: List[QualityCategoryScore] = Field(default_factory=list)
    suggested_improvements: List[str] = Field(default_factory=list)
    affected_sections: List[str] = Field(default_factory=list)
    confidence_limitations: str = ""


class RepurposeBundle(BaseModel):
    linkedin_post: str = ""
    x_thread: List[str] = Field(default_factory=list)
    facebook_post: str = ""
    instagram_caption: str = ""
    email_newsletter: str = ""
    youtube_script: str = ""
    short_video_script: str = ""
    executive_summary: str = ""
    faqs: List[Dict[str, str]] = Field(default_factory=list)
