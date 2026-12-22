# Feature Matrix (`docs/FEATURE_MATRIX.md`)

| Area | Feature | Status | Notes |
| --- | --- | --- | --- |
| Core | Single-run idempotent streaming (`try_stream` fix) | IMPLEMENTED AND VERIFIED | Verified by `tests/test_phase1_stabilization.py` |
| Core | Isolated asset storage & ZIP bundling | IMPLEMENTED AND VERIFIED | `workspace_id/article_id/version_id/assets` |
| Core | `md_with_placeholders` state fix & path sanitization | IMPLEMENTED AND VERIFIED | Verified by unit tests |
| Backend | FastAPI `/api/v1` + `/health/*` | IMPLEMENTED AND VERIFIED | Verified via `TestClient` |
| Backend | SQLAlchemy 2 models + Alembic config | IMPLEMENTED AND VERIFIED | Verified on SQLite; PostgreSQL ready |
| Backend | Auth (JWT + RBAC + Workspace isolation) | IMPLEMENTED AND VERIFIED | Verified by isolation & 401/403 tests |
| AI Engine | Multi-agent LangGraph workflow + 4 modes | IMPLEMENTED AND VERIFIED | Verified with mocked `ProviderRegistry` |
| AI Engine | Multi-provider router (6 providers) | IMPLEMENTED BUT NOT LIVE-VERIFIED | Live keys not configured in test env |
| AI Engine | Citation validation, originality, quality rubric | IMPLEMENTED AND VERIFIED | Verified by workflow test |
| Frontend | Next.js App Router + TipTap + SSE + 28 routes | IMPLEMENTED AND VERIFIED | Typecheck, Vitest, and `next build` |
| Intelligence | Knowledge Base, Brand Voice, Repurpose | IMPLEMENTED AND VERIFIED | API endpoints + workspace isolation |
| Publishing | Calendar, CMS adapters, Multi-format export | IMPLEMENTED BUT NOT LIVE-VERIFIED | Export verified; live CMS awaits creds |
| SaaS | Billing, Quotas, Stripe webhook idempotency, Analytics | IMPLEMENTED AND VERIFIED | Quota & webhook tests pass |
| DevOps | Docker, Compose, GitHub Actions CI, Windows docs | IMPLEMENTED AND VERIFIED | Configs committed |
