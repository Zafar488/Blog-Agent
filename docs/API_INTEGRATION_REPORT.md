# API Integration Report (`docs/API_INTEGRATION_REPORT.md`)

All frontend pages communicate exclusively through `frontend/src/lib/api.ts` using `NEXT_PUBLIC_API_URL` (defaulting to `http://127.0.0.1:8010` locally and `""` behind Nginx in Docker).

## Verified Endpoints (`backend/app/api/v1/cloud_platform.py`)
- `GET /api/v1/system/health` — public health summary for Groq, Tavily, Gemini, PostgreSQL, Supabase API, Redis, Background Worker
- `GET /api/v1/dashboard` — live article counts, job durations, tokens, Redis hit ratio, recent articles
- `POST /api/v1/articles/generate` — idempotent 10-agent LangGraph job trigger
- `GET /api/v1/articles`, `GET /api/v1/articles/{id}`, `PATCH /api/v1/articles/{id}`, `DELETE /api/v1/articles/{id}`, `GET /api/v1/articles/{id}/export/{fmt}`
- `GET /api/v1/jobs/{id}`, `GET /api/v1/jobs/{id}/events` (SSE), `POST /api/v1/jobs/{id}/cancel`, `POST /api/v1/jobs/{id}/retry`
- `GET /api/v1/agents/status`, `GET /api/v1/research/{article_id}`, `GET /api/v1/quality/{article_id}`, `GET /api/v1/images`
- `GET /api/v1/cloud/metrics`, `GET /api/v1/analytics`, `POST /api/v1/benchmarks/run`
