# File Integration Matrix (`docs/FILE_INTEGRATION_MATRIX.md`)

| Module | Imported By | Role | Status |
| --- | --- | --- | --- |
| `src/cloud_blog/agents.py` | `backend/app/api/v1/cloud_platform.py`, `blog_agent_frontend.py` | Authoritative 10-agent LangGraph engine | Active & Verified |
| `src/cloud_blog/redis_store.py` | `src/cloud_blog/agents.py`, `backend/app/api/v1/cloud_platform.py` | Redis Cloud caching, rate limit, lock, progress | Active & Verified |
| `src/cloud_blog/supabase_store.py` | `src/cloud_blog/agents.py`, `backend/app/api/v1/cloud_platform.py` | PostgreSQL + Supabase Storage persistence | Active & Verified |
| `src/cloud_blog/benchmark.py` | `backend/app/api/v1/cloud_platform.py` | Controlled sequential vs. parallel benchmarking | Active & Verified |
| `backend/app/main.py` | `uvicorn app.main:app` | FastAPI entrypoint & routers | Active & Verified |
| `frontend/src/lib/api.ts` | All Next.js pages | Centralized typed API client | Active & Verified |
| `frontend/src/stores/uiStore.ts` | `AppShell.tsx`, `benchmarks/page.tsx` | Zustand UI state (theme, sidebar, toasts) | Active & Verified |
| `blog_agent_backend.py` / `blog_agent_frontend.py` | Legacy Streamlit entrypoint | Preserved legacy implementation | Preserved |
