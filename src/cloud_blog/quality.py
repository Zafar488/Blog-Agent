from __future__ import annotations

import re

from src.cloud_blog.content_validation import WordBudget, prose_words
from typing import Any, Dict, List


def evaluate_honest_quality(
    markdown_text: str,
    topic: str,
    requested_words: int,
    tolerance_pct: float,
    claims: List[Dict[str, Any]],
    seo: Dict[str, Any],
    evidence: List[Dict[str, Any]],
    enable_images: bool = True,
    image_status: str = "Skipped",
) -> Dict[str, Any]:
    """
    Transparent 100-point editorial assessment.
    Never awards full factual support points when semantic verification is incomplete.
    """
    words = prose_words(markdown_text)
    min_w, max_w = WordBudget(requested_words, tolerance_pct).bounds
    word_ok = min_w <= words <= max_w if requested_words > 0 else words > 100

    # 1. Factual support (25)
    claims = [claim for claim in claims if claim.get("verification_method") != "url_membership"]
    total_claims = len(claims)
    supported = [c for c in claims if str(c.get("status", "")).upper() == "SUPPORTED"]
    partial = [c for c in claims if str(c.get("status", "")).upper() == "PARTIALLY_SUPPORTED"]
    unresolved = [
        c
        for c in claims
        if str(c.get("status", "")).upper()
        in ("UNSUPPORTED", "CONTRADICTED", "REQUIRES_REVIEW", "INSUFFICIENT_EVIDENCE")
    ]
    if total_claims == 0:
        fact_score = 5
        verification_coverage = 0.0
    else:
        verified_ratio = (len(supported) + 0.5 * len(partial)) / total_claims
        fact_score = round(25 * verified_ratio)
        verification_coverage = round(
            sum(
                1
                for c in claims
                if str(c.get("status", "")).upper() in ("SUPPORTED", "PARTIALLY_SUPPORTED", "UNSUPPORTED", "CONTRADICTED")
            )
            / total_claims,
            2,
        )

    # 2. Evidence coverage (15)
    ev_score = 15 if len(evidence) >= 5 else (10 if len(evidence) >= 2 else (5 if evidence else 0))

    # 3. Content relevance (15)
    topic_terms = [t for t in re.findall(r"[a-z0-9]{3,}", topic.lower())]
    body_low = markdown_text.lower()
    matched_terms = sum(1 for t in topic_terms if t in body_low)
    rel_score = round(15 * (matched_terms / max(len(topic_terms), 1)))

    # 4. Structure (10)
    h1_ok = len(re.findall(r"^# .+", markdown_text, re.MULTILINE)) == 1
    h2_cnt = len(re.findall(r"^## .+", markdown_text, re.MULTILINE))
    struct_score = 10 if (h1_ok and h2_cnt >= 3) else (6 if h2_cnt >= 2 else 2)

    # 5. Readability (10)
    sents = [s for s in re.split(r"[.!?]+", markdown_text) if s.strip()]
    avg_len = words / max(len(sents), 1)
    read_score = 10 if 8 <= avg_len <= 26 else 6

    # 6. SEO completeness (10)
    kw = (seo.get("primary_keyword") or "").lower()
    seo_score = 10 if (kw and kw in body_low and seo.get("url_slug")) else (5 if seo else 0)

    # 7. Word count compliance (10)
    if word_ok:
        wc_score = 10
    elif requested_words > 0:
        diff_ratio = abs(words - requested_words) / requested_words
        wc_score = max(0, round(10 * (1.0 - diff_ratio)))
    else:
        wc_score = 5

    # 8. Citation integrity (5)
    bad_urls = [c for c in claims if str(c.get("status", "")).upper() == "UNSUPPORTED" and c.get("verification_method") == "url_membership"]
    cite_score = 5 if not bad_urls else 0

    breakdown = {
        "factual_support": fact_score,
        "evidence_coverage": ev_score,
        "content_relevance": rel_score,
        "structure": struct_score,
        "readability": read_score,
        "seo_completeness": seo_score,
        "word_count_compliance": wc_score,
        "citation_integrity": cite_score,
    }
    total_score = sum(breakdown.values())

    if words < 100:
        readiness = "INCOMPLETE"
    elif unresolved:
        readiness = "NEEDS_REVIEW"
    elif total_score >= 75 and word_ok:
        readiness = "READY"
    else:
        readiness = "NEEDS_REVIEW"

    return {
        "label": "Internal Editorial Assessment (not guaranteed factual accuracy)",
        "total_score": total_score,
        "breakdown": breakdown,
        "dimensions": {
            "editorial_quality": total_score,
            "factual_claims": {
                "detected": total_claims,
                "with_evidence": sum(bool(claim.get("supporting_excerpt")) and claim.get("status") != "REQUIRES_REVIEW" for claim in claims),
                "semantically_assessed": sum(claim.get("status") in ("SUPPORTED", "PARTIALLY_SUPPORTED", "UNSUPPORTED", "CONTRADICTED") for claim in claims),
                "unsupported": sum(claim.get("status") == "UNSUPPORTED" for claim in claims),
                "contradicted": sum(claim.get("status") == "CONTRADICTED" for claim in claims),
                "requires_review": len(unresolved),
            },
            "factual_verification_coverage": verification_coverage,
            "requested_feature_completion": {
                "word_count_within_tolerance": word_ok,
                "requested_words": requested_words,
                "actual_words": words,
                "image_status": image_status if enable_images else "Disabled",
            },
            "publication_readiness": readiness,
        },
        "unresolved_claims_count": len(unresolved),
        "needs_revision": not word_ok or total_score < 70,
    }
