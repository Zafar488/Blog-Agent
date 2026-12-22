# AI Workflow (`docs/AI_WORKFLOW.md`)

Implemented in `backend/app/workflows/article_graph.py` with deterministic checks in `backend/app/agents/deterministic.py` and typed schemas in `backend/app/agents/schemas.py`.

## Pipeline Stages
1. **Intent Analysis (`intent`)**: Classifies search intent, audience, technical difficulty, freshness mode, and tone.
2. **Research Planning (`research_plan`)**: Skipped in `quick` mode; generates 3–6 scoped search queries in `standard`/`deep_research`/`custom`.
3. **Parallel Research (`research_exec`)**: Bounded `ThreadPoolExecutor(max_workers=3)` Tavily search, canonical URL deduplication, domain quality scoring.
4. **Strategy & Keywords (`strategy`)**: Keyword intelligence (explicitly marks volume/CPC metrics unavailable without a licensed provider), `ContentBrief`, and competitor gap report.
5. **Parallel Section Writing (`write_section`)**: LangGraph `Send` fan-out per `OutlineSection`, treating `<untrusted_evidence>` strictly as data.
6. **Merge & Verification (`merge_and_verify`)**: Deterministic section ordering, fabricated citation URL rejection, n-gram/paragraph originality check, SEO schema generation, and 100-point `Internal Editorial Assessment` rubric.

## Guards
- Cost cap check (`cost_limit_usd`) and user cancellation check (`is_cancelled`) before every node.
- Event emitter persists `WorkflowEvent` rows for SSE replay.
