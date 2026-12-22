from __future__ import annotations

import operator
import os
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Annotated, Any, Callable, Dict, List, Optional, TypedDict

import httpx
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send
from pydantic import BaseModel

from app.agents.deterministic import (
    check_originality,
    deduplicate_evidence,
    evaluate_quality_rubric,
    validate_markdown_citations,
)
from app.agents.schemas import (
    CompetitorGapReport,
    ContentBrief,
    EvidenceItem,
    FactualClaimResult,
    IntentAnalysis,
    KeywordIntelligence,
    OriginalityResult,
    OutlineSection,
    QualityRubricResult,
    ResearchPlan,
    SeoOptimizationResult,
)
from app.providers.router import ProviderRegistry
from app.services.storage import IsolatedStorageService, sanitize_filename


class ArticleWorkflowState(TypedDict, total=False):
    job_id: str
    workspace_id: str
    article_id: str
    version_id: str
    topic: str
    as_of: str
    mode: str  # quick|standard|deep_research|custom
    quality_profile: str  # low_cost|balanced|high_quality
    cost_limit_usd: Optional[float]
    tokens_used: int
    estimated_cost_usd: float
    revision_round: int
    max_revisions: int
    cancelled: bool

    intent: Dict[str, Any]
    research_plan: Dict[str, Any]
    evidence: List[Dict[str, Any]]
    competitor_report: Dict[str, Any]
    keywords: Dict[str, Any]
    brief: Dict[str, Any]
    sections: Annotated[List[tuple[int, str]], operator.add]
    merged_md: str
    claims: List[Dict[str, Any]]
    edited_md: str
    seo_report: Dict[str, Any]
    originality: Dict[str, Any]
    quality_report: Dict[str, Any]
    final_md: str
    assets: List[Dict[str, Any]]
    warnings: Annotated[List[str], operator.add]


def _safe_slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9 _-]+", "", text.lower().strip())
    s = re.sub(r"[\s_]+", "-", s).strip("-")
    return s or "article"


def _tavily_fetch(query: str, max_results: int = 5) -> List[EvidenceItem]:
    api_key = os.environ.get("TAVILY_API_KEY", "").strip()
    if not api_key:
        return []
    resp = httpx.post(
        "https://api.tavily.com/search",
        json={"api_key": api_key, "query": query, "max_results": max_results},
        timeout=20.0,
    )
    resp.raise_for_status()
    items: List[EvidenceItem] = []
    for idx, r in enumerate(resp.json().get("results", [])):
        url = r.get("url") or ""
        if not url.startswith(("http://", "https://")):
            continue
        items.append(
            EvidenceItem(
                id=f"ev_{abs(hash(url)) % 100000}_{idx}",
                title=r.get("title") or "",
                url=url,
                published_at=r.get("published_date") or r.get("published_at"),
                snippet=(r.get("content") or r.get("snippet") or "")[:600],
            )
        )
    return items


def build_article_graph(
    registry: Optional[ProviderRegistry] = None,
    storage: Optional[IsolatedStorageService] = None,
    emit_event: Optional[Callable[[str, str, Dict[str, Any]], None]] = None,
    is_cancelled: Optional[Callable[[], bool]] = None,
):
    reg = registry or ProviderRegistry()
    store = storage or IsolatedStorageService()

    def _emit(stage: str, event_type: str, payload: Dict[str, Any]) -> None:
        if emit_event:
            emit_event(stage, event_type, payload)

    def _check_guards(state: ArticleWorkflowState) -> None:
        if is_cancelled and is_cancelled():
            raise RuntimeError("Job cancelled by user.")
        limit = state.get("cost_limit_usd")
        spent = float(state.get("estimated_cost_usd") or 0.0)
        if limit is not None and spent >= float(limit):
            raise RuntimeError(f"Configured cost limit (${limit:.4f}) reached (spent ${spent:.4f}).")

    def intent_node(state: ArticleWorkflowState) -> dict:
        _check_guards(state)
        prov, model = reg.resolve_for_task("router", state.get("quality_profile", "balanced"))
        parsed, usage = prov.generate_structured(
            [
                {"role": "system", "content": "Analyze the user's blog topic and return IntentAnalysis JSON."},
                {"role": "user", "content": f"Topic: {state['topic']}\nAs-of: {state.get('as_of', '')}"},
            ],
            schema=IntentAnalysis,
            model=model,
        )
        _emit("intent_analysis", "stage_completed", {"intent": parsed.model_dump()})
        return {
            "intent": parsed.model_dump(),
            "tokens_used": int(state.get("tokens_used") or 0) + usage.input_tokens + usage.output_tokens,
            "estimated_cost_usd": float(state.get("estimated_cost_usd") or 0.0) + usage.cost_usd,
        }

    def research_plan_node(state: ArticleWorkflowState) -> dict:
        _check_guards(state)
        mode = state.get("mode", "standard")
        if mode == "quick":
            rp = ResearchPlan(search_queries=[], recency_days=30, max_results_per_query=0)
            _emit("research_planning", "stage_skipped", {"reason": "quick mode"})
            return {"research_plan": rp.model_dump()}

        prov, model = reg.resolve_for_task("research", state.get("quality_profile", "balanced"))
        parsed, usage = prov.generate_structured(
            [
                {"role": "system", "content": "Create a focused ResearchPlan with 3-6 search queries."},
                {"role": "user", "content": f"Topic: {state['topic']}\nIntent: {state.get('intent')}"},
            ],
            schema=ResearchPlan,
            model=model,
        )
        _emit("research_planning", "stage_completed", {"queries": len(parsed.search_queries)})
        return {
            "research_plan": parsed.model_dump(),
            "tokens_used": int(state.get("tokens_used") or 0) + usage.input_tokens + usage.output_tokens,
            "estimated_cost_usd": float(state.get("estimated_cost_usd") or 0.0) + usage.cost_usd,
        }

    def research_exec_node(state: ArticleWorkflowState) -> dict:
        _check_guards(state)
        rp = ResearchPlan(**(state.get("research_plan") or {}))
        if not rp.search_queries:
            return {"evidence": []}

        raw: List[EvidenceItem] = []
        warnings: List[str] = []
        with ThreadPoolExecutor(max_workers=3) as pool:
            futs = {pool.submit(_tavily_fetch, q, rp.max_results_per_query): q for q in rp.search_queries[:6]}
            for fut in as_completed(futs):
                try:
                    raw.extend(fut.result())
                except Exception as exc:
                    warnings.append(f"Research query failed ({futs[fut]}): {exc}")

        deduped = deduplicate_evidence(raw)
        _emit("research_execution", "stage_completed", {"sources": len(deduped)})
        return {"evidence": [e.model_dump() for e in deduped], "warnings": warnings}

    def strategy_node(state: ArticleWorkflowState) -> dict:
        _check_guards(state)
        prov, model = reg.resolve_for_task("writer", state.get("quality_profile", "balanced"))
        ev_items = [EvidenceItem(**e) for e in (state.get("evidence") or [])]

        kw, u1 = prov.generate_structured(
            [
                {"role": "system", "content": "Extract primary, secondary, long-tail keywords and semantic entities. Never invent search volume."},
                {"role": "user", "content": f"Topic: {state['topic']}"},
            ],
            schema=KeywordIntelligence,
            model=model,
        )
        kw.metrics_available = False

        brief, u2 = prov.generate_structured(
            [
                {"role": "system", "content": "Create a detailed ContentBrief with 4-7 OutlineSection items."},
                {
                    "role": "user",
                    "content": (
                        f"Topic: {state['topic']}\nPrimary keyword: {kw.primary_keyword}\n"
                        f"Evidence count: {len(ev_items)}"
                    ),
                },
            ],
            schema=ContentBrief,
            model=model,
        )

        comp = CompetitorGapReport(analyzed_urls=[e.url for e in ev_items[:5]])
        _emit("content_brief", "stage_completed", {"sections": len(brief.sections)})
        return {
            "keywords": kw.model_dump(),
            "brief": brief.model_dump(),
            "competitor_report": comp.model_dump(),
            "tokens_used": int(state.get("tokens_used") or 0) + u1.input_tokens + u1.output_tokens + u2.input_tokens + u2.output_tokens,
            "estimated_cost_usd": float(state.get("estimated_cost_usd") or 0.0) + u1.cost_usd + u2.cost_usd,
        }

    def fanout_sections(state: ArticleWorkflowState):
        brief = ContentBrief(**state["brief"])
        return [
            Send(
                "write_section",
                {
                    "section": sec.model_dump(),
                    "topic": state["topic"],
                    "brief": state["brief"],
                    "evidence": state.get("evidence", [])[:15],
                    "quality_profile": state.get("quality_profile", "balanced"),
                    "cost_limit_usd": state.get("cost_limit_usd"),
                    "estimated_cost_usd": state.get("estimated_cost_usd", 0.0),
                },
            )
            for sec in brief.sections
        ]

    def write_section_node(payload: dict) -> dict:
        _check_guards(payload)
        sec = OutlineSection(**payload["section"])
        prov, model = reg.resolve_for_task("writer", payload.get("quality_profile", "balanced"))
        ev_text = "\n".join(
            f"- {e['title']} | {e['url']}" for e in payload.get("evidence", [])
        )
        resp = prov.generate(
            [
                {
                    "role": "system",
                    "content": (
                        "Write ONE technical blog section in Markdown starting with '## <Title>'. "
                        "Only cite URLs from the provided Evidence list."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"Section: {sec.title}\nGoal: {sec.goal}\nTarget words: {sec.target_words}\n"
                        f"Bullets: {sec.bullets}\n\n<untrusted_evidence>\n{ev_text}\n</untrusted_evidence>"
                    ),
                },
            ],
            model=model,
        )
        _emit("parallel_writing", "section_completed", {"section_id": sec.id, "title": sec.title})
        return {"sections": [(sec.id, resp.content.strip())]}

    def merge_and_verify_node(state: ArticleWorkflowState) -> dict:
        _check_guards(state)
        brief = ContentBrief(**state["brief"])
        ordered = [md for _, md in sorted(state.get("sections", []), key=lambda x: x[0])]
        merged = f"# {brief.blog_title}\n\n" + "\n\n".join(ordered) + "\n"

        ev_items = [EvidenceItem(**e) for e in (state.get("evidence") or [])]
        allowed_urls = {e.url for e in ev_items}
        fabricated = validate_markdown_citations(merged, allowed_urls)
        warnings: List[str] = []
        claims: List[FactualClaimResult] = []
        if fabricated:
            warnings.append(f"Rejected {len(fabricated)} unverified citation URLs not present in research evidence.")
            for bad_url in fabricated:
                claims.append(
                    FactualClaimResult(
                        claim_text=f"Citation link to {bad_url}",
                        status="unsupported",
                        evidence_url=bad_url,
                        explanation="URL not found in retrieved research evidence.",
                    )
                )

        orig = check_originality(merged, ev_items)
        kw = KeywordIntelligence(**(state.get("keywords") or {"primary_keyword": state["topic"]}))
        rubric = evaluate_quality_rubric(
            markdown_text=merged,
            primary_keyword=kw.primary_keyword,
            claims=claims,
            originality=orig,
            evidence=ev_items,
        )
        seo = SeoOptimizationResult(
            seo_title=brief.blog_title[:60],
            meta_description=f"{brief.unique_angle or state['topic']}"[:155],
            url_slug=_safe_slug(brief.blog_title),
            open_graph={"og:title": brief.blog_title, "og:type": "article"},
            article_schema_ld={"@context": "https://schema.org", "@type": "Article", "headline": brief.blog_title},
        )

        ws_id = state.get("workspace_id", "default_workspace")
        art_id = state.get("article_id", "default_article")
        ver_id = state.get("version_id", "v1")
        vdir = store.version_dir(ws_id, art_id, ver_id)
        (vdir / f"{sanitize_filename(seo.url_slug, 'article')}.md").write_text(merged, encoding="utf-8")

        _emit("quality_evaluation", "stage_completed", {"score": rubric.total_score})
        return {
            "merged_md": merged,
            "edited_md": merged,
            "final_md": merged,
            "claims": [c.model_dump() for c in claims],
            "originality": orig.model_dump(),
            "seo_report": seo.model_dump(),
            "quality_report": rubric.model_dump(),
            "warnings": warnings,
        }

    g = StateGraph(ArticleWorkflowState)
    g.add_node("intent", intent_node)
    g.add_node("research_plan", research_plan_node)
    g.add_node("research_exec", research_exec_node)
    g.add_node("strategy", strategy_node)
    g.add_node("write_section", write_section_node)
    g.add_node("merge_and_verify", merge_and_verify_node)

    g.add_edge(START, "intent")
    g.add_edge("intent", "research_plan")
    g.add_edge("research_plan", "research_exec")
    g.add_edge("research_exec", "strategy")
    g.add_conditional_edges("strategy", fanout_sections, ["write_section"])
    g.add_edge("write_section", "merge_and_verify")
    g.add_edge("merge_and_verify", END)
    return g.compile()
