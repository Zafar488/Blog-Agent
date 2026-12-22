# Target System Architecture (`docs/ARCHITECTURE.md`)

## 1. Architectural Style
**Modular Monolith** with clean domain boundaries, durable background job execution, isolated workspace storage, and a decoupled Next.js frontend communicating with a versioned FastAPI REST + SSE backend.

```mermaid
flowchart TB
    subgraph Client["Frontend (Next.js App Router + TypeScript)"]
        UI[SaaS Dashboard / TipTap Editor / Studio]
        SSE[SSE Progress Stream]
    end

    subgraph API["Backend API (FastAPI + Pydantic v2)"]
        Auth[JWT / Workspace RBAC Middleware]
        Routes["/api/v1/* REST + /health/*"]
        Stream["/api/v1/jobs/{id}/events (SSE)"]
    end

    subgraph Workers["Durable Execution & AI Engine"]
        Queue[Job Queue / Background Worker]
        LG[LangGraph Multi-Agent Workflow]
        Providers[Model Router: Groq, OpenAI, Gemini, Anthropic, OpenRouter, Ollama]
    end

    subgraph Data["Persistence & Storage"]
        PG[(PostgreSQL + pgvector + RLS)]
        Redis[(Redis Cache / PubSub / Rate Limit)]
        Storage["Isolated Asset Storage: workspace_id/article_id/version_id/assets"]
    end

    UI --> Routes
    SSE --> Stream
    Routes --> Auth --> PG
    Routes --> Queue
    Queue --> LG
    LG --> Providers
    LG --> PG
    LG --> Storage
    LG --> Redis
    Stream --> Redis
```

## 2. Multi-Tenant Isolation
- Every domain entity (`articles`, `article_versions`, `generation_jobs`, `research_sources`, `brand_profiles`, `knowledge_documents`, `media_assets`, `publishing_connections`) is scoped by `workspace_id`.
- Storage keys follow `workspace_id / article_id / version_id / assets/<sanitized_filename>`.
- Path traversal is blocked via canonical path containment checks.

## 3. Idempotent & Durable Generation
- Every generation request requires or generates a unique `idempotency_key` scoped to `(workspace_id, idempotency_key)`.
- One generation request creates exactly **one** `GenerationJob` and **one** LangGraph execution.
- Streaming (`SSE`) subscribes to persisted `workflow_events` + Redis/in-process pubsub; reconnecting or refreshing replays persisted events without restarting the graph.
- LangGraph checkpoints and stage outputs are persisted so failed jobs can resume from the last valid checkpoint.
