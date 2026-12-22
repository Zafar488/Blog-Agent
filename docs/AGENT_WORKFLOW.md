# 10-Agent LangGraph Workflow (`docs/AGENT_WORKFLOW.md`)

Implemented in `src/cloud_blog/agents.py` (`build_ten_agent_graph`).

```mermaid
flowchart LR
    S[1. Supervisor] --> R[2. Research]
    R --> P[3. Content Planner]
    P --> SEO[4. SEO Analyzer]
    SEO -->|Send fan-out| W[5. Parallel Writers]
    W --> FC[6. Fact Checker]
    FC --> ED[7. Professional Editor]
    ED --> IG[8. Image Generator]
    IG --> QE[9. Quality Evaluator]
    QE --> EX[10. Export & Storage]
```

## Generation Modes
- **Quick**: Skips Tavily web research & Gemini image generation; writes 3 concise sections.
- **Standard**: Research + 5-section parallel writing + SEO + editing + quality evaluation.
- **Advanced**: Full 10-agent pipeline including fact-checking, Gemini image generation, compression, and Supabase Storage upload.
