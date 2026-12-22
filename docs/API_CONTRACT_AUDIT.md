# API Contract Audit (`docs/API_CONTRACT_AUDIT.md`)

| Endpoint | Frontend Caller | Backend Handler | Auth | Test Result |
| --- | --- | --- | --- | --- |
| `POST /api/v1/auth/register` | `register/page.tsx` | `auth.py:register` | Public | `PASS — LIVE VERIFIED` (201) |
| `POST /api/v1/auth/login` | `login/page.tsx` | `auth.py:login` | Public | `PASS — AUTOMATED TEST VERIFIED` |
| `GET /api/v1/dashboard` | `dashboard/page.tsx` | `cloud_platform.py:get_dashboard` | JWT | `PASS — LIVE VERIFIED` (200) |
| `POST /api/v1/articles/generate` | `generator/page.tsx` | `cloud_platform.py:generate_article` | JWT | `PASS — LIVE VERIFIED` (202) |
| `GET /api/v1/jobs/{id}` | `generator/page.tsx` | `cloud_platform.py:get_job_status` | JWT | `PASS — LIVE VERIFIED` (200) |
| `GET /api/v1/jobs/{id}/events` | `generator/page.tsx` | `cloud_platform.py:get_job_sse` | JWT | `PASS — AUTOMATED TEST VERIFIED` |
| `GET /api/v1/agents/status` | `monitor/page.tsx`, `history/page.tsx` | `cloud_platform.py:get_agents_status` | JWT | `PASS — LIVE VERIFIED` (200) |
| `GET /api/v1/research/{article_id}` | `research/page.tsx` | `cloud_platform.py:get_article_research` | JWT | `PASS — LIVE VERIFIED` (200) |
| `GET /api/v1/quality/{article_id}` | `quality/page.tsx` | `cloud_platform.py:get_article_quality` | JWT | `PASS — LIVE VERIFIED` (200) |
| `GET /api/v1/articles` / `{id}` | `articles/page.tsx`, `articles/[id]/page.tsx` | `cloud_platform.py` | JWT | `PASS — LIVE VERIFIED` (200) |
| `PATCH /api/v1/articles/{id}` | `articles/[id]/page.tsx` | `cloud_platform.py:patch_user_article` | JWT | `PASS — LIVE VERIFIED` (200) |
| `GET /api/v1/articles/{id}/export/{fmt}` | `articles/[id]/page.tsx` | `cloud_platform.py:export_user_article` | JWT | `PASS — LIVE VERIFIED` (MD/HTML/PDF/DOCX/ZIP) |
| `GET /api/v1/cloud/metrics` | `cloud/page.tsx` | `cloud_platform.py:get_cloud_metrics` | JWT | `PASS — AUTOMATED TEST VERIFIED` |
| `POST /api/v1/benchmarks/run` | `benchmarks/page.tsx` | `cloud_platform.py:run_benchmark` | JWT | `PASS — AUTOMATED TEST VERIFIED` |
| `GET /api/v1/system/health` | `dashboard/page.tsx`, `settings/page.tsx` | `cloud_platform.py:get_system_health` | Public | `PASS — LIVE VERIFIED` (200) |
