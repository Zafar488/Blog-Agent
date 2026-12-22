# Implementation Plan (`docs/IMPLEMENTATION_PLAN.md`)

| Phase | Scope | Key Deliverables | Verification Gate |
| --- | --- | --- | --- |
| **Phase 0** | Forensic Audit | `CODE_AUDIT.md`, `ARCHITECTURE.md`, `IMPLEMENTATION_PLAN.md`, `FEATURE_MATRIX.md` | Baseline audit complete |
| **Phase 1** | Core Stabilization | Fix `try_stream` duplicate execution, fix `md_with_placeholders` state key, isolate storage (`workspace_id/article_id/version_id/assets`), sanitize paths/HTML, add `pyproject.toml`, `.env.example`, `.gitignore`, baseline pytest suite | All Phase 1 unit/regression tests pass |
| **Phase 2** | Backend Foundation | `backend/app/` FastAPI modular monolith, SQLAlchemy 2 models, Alembic migrations, Auth/JWT & Workspace RBAC, isolated storage service, durable job runner, `/health/*` & `/api/v1/*` | API & DB integration tests pass |
| **Phase 3** | Multi-Agent AI Engine | Typed LangGraph workflow (15 agent capabilities, 4 generation modes, multi-provider router, bounded retries, claim verification, SEO, originality, quality rubric, cancellation) | Workflow & contract tests pass |
| **Phase 4** | Professional Frontend | `frontend/` Next.js App Router + TypeScript + Tailwind + shadcn/ui + TipTap editor + SSE progress + all SaaS pages | `tsc --noEmit`, Vitest, `next build` pass |
| **Phase 5** | Intelligence Features | Knowledge Base RAG (`pgvector`/hybrid retrieval), Brand Voice Engine, Competitor Analysis, Content Refresh, Repurposing | Unit & API tests pass |
| **Phase 6** | Publishing & Automation | Content Calendar, WordPress/Ghost/Webflow/Shopify connectors, approval gates, scheduled jobs, multi-format export (MD, HTML, PDF, DOCX, JSON, ZIP) | Export & connector contract tests pass |
| **Phase 7** | Commercial SaaS | Subscriptions/plans, Stripe test-mode webhooks, usage metering, quota enforcement, analytics, admin | Concurrency & webhook idempotency tests pass |
| **Phase 8** | Hardening & Release | Dockerfiles, `docker-compose.yml`, GitHub Actions CI, full regression suite, Windows PowerShell docs, final engineering report | Full test & build suite green |
