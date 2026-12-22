# API Documentation (`docs/API_DOCUMENTATION.md`)

Base URL: `http://localhost:8000` (OpenAPI UI at `/docs`, spec at `/openapi.json`).

## Health
- `GET /health` — liveness summary (`{"status": "ok"}`)
- `GET /health/live` — process liveness
- `GET /health/ready` — database readiness check (`503` if DB unavailable)

## Auth & Workspaces (`/api/v1`)
- `POST /api/v1/auth/register` — create user profile, default workspace, owner membership, and free subscription
- `POST /api/v1/auth/login` — authenticate and receive JWT bearer token
- `GET /api/v1/auth/me` — current user & workspace memberships
- `POST /api/v1/workspaces` — create workspace
- `GET /api/v1/workspaces` — list user workspaces
- `POST /api/v1/workspaces/{workspace_id}/members/invite` — invite team member (admin+)

## Articles & Exports (`/api/v1/workspaces/{workspace_id}/articles`)
- `POST /articles` — create article & initial version
- `GET /articles` — list workspace articles (filterable by `status_filter`, paginated)
- `GET /articles/{article_id}` — get article + current version markdown
- `PATCH /articles/{article_id}` — update title, status (validated transitions), or create new version with `expected_lock_version` (`409` on conflict)
- `GET /articles/{article_id}/export/{fmt}` — export as `markdown`, `html`, `pdf`, `docx`, `json`, or `zip` (isolated assets only)

## Generation Jobs & SSE (`/api/v1/workspaces/{workspace_id}/jobs`)
- `POST /jobs` — idempotent job creation (`idempotency_key`), quota reservation, background LangGraph execution
- `GET /jobs/{job_id}` — job status, stage, token usage, estimated cost
- `POST /jobs/{job_id}/cancel` — cancel running job
- `GET /jobs/{job_id}/events` — SSE stream replaying persisted `workflow_events` without restarting generation

## Intelligence, Publishing, Billing & Analytics
- `POST /workspaces/{workspace_id}/knowledge/documents` — upload workspace-isolated document (`txt`, `md`, `csv`, `pdf`, `docx`)
- `POST /workspaces/{workspace_id}/knowledge/search` — hybrid search over workspace document chunks
- `POST /workspaces/{workspace_id}/brand-profiles` & `GET /brand-profiles` — brand voice management
- `POST /workspaces/{workspace_id}/articles/{article_id}/repurpose` — repurpose into LinkedIn, X, summary
- `POST /workspaces/{workspace_id}/calendar` & `GET /calendar` — timezone-aware content calendar
- `POST /workspaces/{workspace_id}/publishing/connections` — store encrypted CMS credentials
- `POST /workspaces/{workspace_id}/publishing/publish` — idempotent publishing with explicit `approved=true` gate
- `GET /workspaces/{workspace_id}/billing/summary` — plan limits & current period usage
- `GET /workspaces/{workspace_id}/analytics/summary` — real DB metrics (no fabricated stats)
- `POST /api/v1/webhooks/stripe` — HMAC-verified, idempotent Stripe webhook handler
