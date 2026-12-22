from __future__ import annotations

import re
from typing import Dict, List, Set, Tuple
from urllib.parse import urlparse, urlunparse

from app.agents.schemas import (
    EvidenceItem,
    FactualClaimResult,
    OriginalityResult,
    QualityCategoryScore,
    QualityRubricResult,
)


def canonicalize_url(raw_url: str) -> tuple[str, str]:
    """Return (canonical_url, domain) stripping tracking query params and fragments."""
    parsed = urlparse((raw_url or "").strip())
    scheme = parsed.scheme.lower() or "https"
    netloc = parsed.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    path = parsed.path.rstrip("/") or "/"
    clean = urlunparse((scheme, netloc, path, "", "", ""))
    return clean, netloc


def score_source_quality(domain: str, published_at: str | None) -> float:
    score = 0.5
    if domain.endswith(".gov") or domain.endswith(".edu") or "docs." in domain or "github.com" in domain:
        score += 0.3
    elif any(k in domain for k in ("arxiv.org", "ieee.org", "acm.org", "python.org")):
        score += 0.25
    if published_at:
        score += 0.1
    return min(round(score, 2), 1.0)


def deduplicate_evidence(items: List[EvidenceItem]) -> List[EvidenceItem]:
    seen: Dict[str, EvidenceItem] = {}
    for item in items:
        if not item.url:
            continue
        canon, domain = canonicalize_url(item.url)
        item.canonical_url = canon
        item.domain = domain
        item.quality_score = score_source_quality(domain, item.published_at)
        if canon not in seen or item.quality_score > seen[canon].quality_score:
            seen[canon] = item
    return sorted(seen.values(), key=lambda e: e.quality_score, reverse=True)


def _ngrams(text: str, n: int = 4) -> Set[Tuple[str, ...]]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    if len(words) < n:
        return set()
    return {tuple(words[i : i + n]) for i in range(len(words) - n + 1)}


def check_originality(markdown_text: str, evidence: List[EvidenceItem]) -> OriginalityResult:
    paragraphs = [p.strip() for p in markdown_text.split("\n\n") if len(p.strip()) > 60 and not p.strip().startswith("#")]
    seen_para: Set[str] = set()
    repeated: List[str] = []
    for p in paragraphs:
        norm = re.sub(r"\s+", " ", p.lower())
        if norm in seen_para:
            repeated.append(p[:140])
        seen_para.add(norm)

    article_grams = _ngrams(markdown_text, 5)
    max_sim = 0.0
    matches: List[Dict[str, object]] = []
    for ev in evidence:
        if not ev.snippet:
            continue
        ev_grams = _ngrams(ev.snippet, 5)
        if not ev_grams or not article_grams:
            continue
        overlap = len(article_grams & ev_grams) / max(len(ev_grams), 1)
        if overlap > max_sim:
            max_sim = overlap
        if overlap >= 0.35:
            matches.append({"url": ev.url, "similarity": round(overlap, 2), "excerpt": ev.snippet[:160]})

    return OriginalityResult(
        max_ngram_similarity=round(max_sim, 3),
        repeated_paragraphs=repeated,
        matching_passages=matches,
        passed=(max_sim < 0.6 and len(repeated) == 0),
    )


def validate_markdown_citations(markdown_text: str, allowed_urls: Set[str]) -> List[str]:
    """Return any external citation URLs in Markdown that are NOT in allowed_urls."""
    found_urls = re.findall(r"\]\((https?://[^)\s]+)\)", markdown_text)
    fabricated: List[str] = []
    allowed_canon = {canonicalize_url(u)[0] for u in allowed_urls}
    for u in found_urls:
        canon, _ = canonicalize_url(u)
        if canon not in allowed_canon and u not in allowed_urls:
            fabricated.append(u)
    return fabricated


def evaluate_quality_rubric(
    markdown_text: str,
    primary_keyword: str,
    claims: List[FactualClaimResult],
    originality: OriginalityResult,
    evidence: List[EvidenceItem],
    forbidden_terms: List[str] | None = None,
) -> QualityRubricResult:
    blocking: List[str] = []
    categories: List[QualityCategoryScore] = []

    # 1. Factual support (25)
    unsupported = [c for c in claims if c.status in ("unsupported", "contradicted")]
    if not claims:
        fact_score = 18
        fact_pass = ["No unverified material claims flagged"]
        fact_fail: List[str] = []
    else:
        ratio = sum(1 for c in claims if c.status == "supported") / len(claims)
        fact_score = round(25 * ratio)
        fact_pass = [f"{len(claims) - len(unsupported)}/{len(claims)} claims supported"]
        fact_fail = [f"Unsupported/contradicted claim: {c.claim_text[:80]}" for c in unsupported]
        if unsupported:
            blocking.append(f"{len(unsupported)} unsupported or contradicted factual claims require review.")
    categories.append(QualityCategoryScore(category="Factual support", score=fact_score, max_score=25, passed_checks=fact_pass, failed_checks=fact_fail))

    # 2. Search intent & SEO (15)
    kw_present = bool(primary_keyword and primary_keyword.lower() in markdown_text.lower())
    seo_score = 15 if kw_present else 8
    categories.append(
        QualityCategoryScore(
            category="Search intent and SEO",
            score=seo_score,
            max_score=15,
            passed_checks=["Primary keyword present"] if kw_present else [],
            failed_checks=[] if kw_present else ["Primary keyword missing from body"],
        )
    )

    # 3. Readability (10)
    words = re.findall(r"\b\w+\b", markdown_text)
    sentences = [s for s in re.split(r"[.!?]+", markdown_text) if s.strip()]
    avg_len = len(words) / max(len(sentences), 1)
    read_score = 10 if avg_len <= 24 else 6
    categories.append(
        QualityCategoryScore(
            category="Readability",
            score=read_score,
            max_score=10,
            passed_checks=[f"Average sentence length: {avg_len:.1f} words"],
            failed_checks=[] if avg_len <= 24 else ["Sentences average >24 words"],
        )
    )

    # 4. Structure (10)
    h1_count = len(re.findall(r"^# .+", markdown_text, re.MULTILINE))
    h2_count = len(re.findall(r"^## .+", markdown_text, re.MULTILINE))
    struct_score = 10 if h1_count == 1 and h2_count >= 3 else 5
    categories.append(
        QualityCategoryScore(
            category="Structure",
            score=struct_score,
            max_score=10,
            passed_checks=[f"{h1_count} H1, {h2_count} H2 headings"],
            failed_checks=[] if struct_score == 10 else ["Expected 1 H1 and >=3 H2 sections"],
        )
    )

    # 5. Source quality (15)
    avg_q = sum(e.quality_score for e in evidence) / len(evidence) if evidence else 0.5
    src_score = round(15 * avg_q)
    categories.append(
        QualityCategoryScore(
            category="Source quality",
            score=src_score,
            max_score=15,
            passed_checks=[f"{len(evidence)} unique sources evaluated"],
            failed_checks=[] if evidence else ["No external sources attached"],
        )
    )

    # 6. Originality (10)
    orig_score = 10 if originality.passed else 4
    categories.append(
        QualityCategoryScore(
            category="Originality",
            score=orig_score,
            max_score=10,
            passed_checks=["No repeated paragraphs or high snippet overlap"] if originality.passed else [],
            failed_checks=[] if originality.passed else ["High overlap or repeated paragraphs detected"],
        )
    )

    # 7. Brand consistency (10)
    found_forbidden = [t for t in (forbidden_terms or []) if t.lower() in markdown_text.lower()]
    brand_score = 10 if not found_forbidden else 3
    categories.append(
        QualityCategoryScore(
            category="Brand consistency",
            score=brand_score,
            max_score=10,
            passed_checks=["No forbidden terms found"] if not found_forbidden else [],
            failed_checks=[f"Forbidden term used: {t}" for t in found_forbidden],
        )
    )

    # 8. Formatting (5)
    unclosed_fences = markdown_text.count("```") % 2 != 0
    fmt_score = 2 if unclosed_fences else 5
    categories.append(
        QualityCategoryScore(
            category="Formatting",
            score=fmt_score,
            max_score=5,
            passed_checks=[] if unclosed_fences else ["Valid Markdown fences"],
            failed_checks=["Unclosed code fence"] if unclosed_fences else [],
        )
    )

    total = sum(c.score for c in categories)
    return QualityRubricResult(
        label="Internal Editorial Assessment",
        total_score=total,
        blocking_issues=blocking,
        categories=categories,
        suggested_improvements=[f for c in categories for f in c.failed_checks],
        confidence_limitations="Readability and originality checks are heuristic against retrieved sources.",
    )
