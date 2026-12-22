# Cloud-Based Multi-Agent AI Blogging System Using LangGraph and AWS
**University Cloud Computing Semester Project Report**

---

## 1. Abstract
This project presents a fault-tolerant, cloud-native **Multi-Agent AI Blogging System** orchestrated with **LangGraph** and deployed using **Docker**, **Nginx**, **Supabase (PostgreSQL + Storage)**, **Redis Cloud**, **Groq LLM**, **Tavily Search**, and **Google Gemini** for **AWS EC2/Lightsail**. The system decomposes technical article creation into 10 specialized agents—Supervisor, Research, Content Planner, SEO Analyzer, Parallel Writer, Fact Checker, Professional Editor, Image Generator, Quality Evaluator, and Export & Storage—demonstrating parallel fan-out/fan-in execution, distributed caching, cloud database persistence, and automated quality verification.

## 2. Introduction & Problem Statement
Single-prompt LLM blog generators suffer from high latency, hallucinated citations, duplicate API execution during streaming failures, unisolated local storage, and lack of observability. This project addresses these limitations by migrating a single-file prototype into a modular, containerized cloud architecture with strict tenant isolation, idempotent execution, Redis caching, and PostgreSQL persistence.

## 3. Proposed Solution & Objectives
- Eliminate duplicate paid API calls via single-pass LangGraph `stream()` accumulation (`try_stream()`).
- Orchestrate 10 specialized agents with parallel section writing (`Send` fan-out).
- Persist structured records in Supabase PostgreSQL and assets in isolated storage (`user_id/article_id/assets`) + Supabase Storage.
- Accelerate repeated research/LLM calls and enforce rate limits using Redis Cloud with graceful fallback.
- Provide real-time multi-agent telemetry, Plotly workflow visualization, and controlled benchmarking.

## 4. Functional & Non-Functional Requirements
- **Functional**: Multi-mode generation (`quick`, `standard`, `advanced`), Tavily web research, SEO analysis, fact-checking, Gemini image generation + compression, deterministic exports (MD/PDF/DOCX/HTML/ZIP), and article history.
- **Non-Functional**: Fault tolerance (bounded retries with jitter, graceful degradation), security (passcode gate, secret redaction, path traversal protection, SQLAlchemy parameterized queries), portability (Docker + AWS EC2/Lightsail), and observability.

## 5. Literature Review Outline
1. *Multi-Agent LLM Orchestration*: Stateful graph-based workflows (LangGraph) vs linear chains for parallel task decomposition.
2. *Retrieval-Augmented Factuality*: Grounding LLM outputs in live web search (Tavily) and deterministic citation URL validation.
3. *Cloud Caching & Fault Tolerance*: Cache-aside patterns with Redis, exponential backoff with jitter, and circuit-breaker isolation.

## 6. System & Cloud Computing Architecture

```mermaid
flowchart TB
    User[Browser] -->|HTTP/SSE :80| Nginx[Nginx Reverse Proxy]
    Nginx -->|/| Next[Next.js 15 Frontend :3000]
    Nginx -->|/api/| API[FastAPI Backend :8000]
    API --> LG[LangGraph 10-Agent Engine]
    LG --> Groq[Groq LLM API]
    LG --> Tavily[Tavily Search API]
    LG --> Gemini[Google Gemini Image API]
    LG <--> Redis[(Redis Cloud Cache & Rate Limit)]
    LG <--> SupaPG[(Supabase PostgreSQL)]
    LG --> SupaStore[(Supabase Storage Bucket)]
```

### Data Flow Diagram (DFD) & Sequence Diagram
```mermaid
sequenceDiagram
    participant U as User (Streamlit)
    participant S as Supervisor
    participant R as Research + Redis
    participant W as Parallel Writers
    participant FC as Fact Checker
    participant DB as Supabase PostgreSQL
    U->>S: Topic + Mode + Controls
    S->>R: Search queries
    R->>DB: Store sources (after Redis check)
    S->>W: Fan-out sections (Send)
    W-->>FC: Merged Markdown
    FC->>DB: Persist claims, quality report, article
    DB-->>U: Render Monitor, Editor, Exports
```

### Database ER Overview
`cb_users (1) ──< cb_articles (1) ──< cb_article_versions / cb_research_sources / cb_factual_claims / cb_generated_images / cb_quality_reports`  
`cb_users (1) ──< cb_generation_jobs (1) ──< cb_agent_executions / cb_token_usage`

## 7. Algorithms & Methodology
1. **Idempotent Single-Stream Execution**: Accumulates state deltas from `graph.stream(..., stream_mode="updates")` in a single pass, preventing duplicate `invoke()` calls.
2. **Cache-Aside Research**: Hashes `(query, as_of, depth)` into `cb:tavily:<sha256>` with a 3600s TTL in Redis Cloud; falls back transparently on cache miss or Redis outage.
3. **Deterministic Citation Verification**: Extracts all Markdown URLs `[label](url)` and verifies membership against the set of Tavily-retrieved URLs.

## 8. Implementation, Testing & Experimental Evaluation
- **Automated Testing**: 23 `pytest` tests covering all 10 agents, user isolation, Redis graceful degradation, image failure recovery, ZIP isolation, and controlled benchmarking.
- **Live Cloud Connectivity**: Verified live against Groq, Tavily, Gemini, Supabase PostgreSQL, Supabase API, and Redis Cloud (`scripts/check_integrations.py`).
- **Controlled Benchmarking**: Uses `run_controlled_benchmark()` in `src/cloud_blog/benchmark.py` to measure actual sequential vs. parallel execution times and export CSV/JSON reports without fabricating results.

## 9. Limitations & Future Work
- Single-node Docker Compose deployment; future work includes Celery/SQS distributed workers and automated TLS via AWS ALB + ACM.
- Automated fact-checking currently validates citation URLs and structural claims; future work can add NLI entailment models.

## 10. Conclusion
The system successfully demonstrates cloud computing principles—containerization, managed cloud databases, distributed caching, concurrent multi-agent execution, and fault tolerance—in a working, tested, AWS-ready application.

## 11. Verified References
- LangGraph Documentation: https://langchain-ai.github.io/langgraph/
- Streamlit Documentation: https://docs.streamlit.io/
- Supabase PostgreSQL & Storage Docs: https://supabase.com/docs
- Redis Documentation: https://redis.io/docs/
- Groq API Reference: https://console.groq.com/docs
- Tavily Search API: https://docs.tavily.com/
- Google Gemini API (`google-genai`): https://ai.google.dev/
