# Forensic Audit (`docs/FORENSIC_AUDIT.md`)

**Project:** ContentPulse (`E:\ali blog agent`)  
**Scope:** `frontend/`, `backend/`, `src/cloud_blog/`, `infrastructure/`, `scripts/`, `tests/`, legacy `blog_agent_*.py`

## Findings Summary
| ID | Severity | Area | Finding | Resolution |
| --- | --- | --- | --- | --- |
| **AUD-01** | P0 | `backend/app/api/v1/cloud_platform.py` | Parallel `Send` writer threads shared a single SQLAlchemy `Session` in `on_agent_progress`, causing `InvalidRequestError: Method 'commit()' can't be called here` | Fixed with `threading.Lock` + per-event `SessionLocal()` |
| **AUD-02** | P0 | `src/cloud_blog/agents.py` | `tokens_used` lacked `Annotated[int, operator.add]` for concurrent fan-out; Groq `structured()` appended `system` after `user` and fell back to non-chat models (`orpheus`/`safeguard`) | Fixed `Annotated[int, operator.add]`, merged schema into leading `system` message, and filtered non-chat models |
| **AUD-03** | P0 | `backend/app/core/config.py` / `.env` | `CORS_ORIGINS` only allowed `:3000`, causing browser `Failed to fetch` from `:3010` | Added `:3010` origins to `CORS_ORIGINS` |
| **AUD-04** | P1 | `backend/app/api/v1/cloud_platform.py` | `GET /api/v1/jobs/{id}/events` was one-shot instead of tailing live `WorkflowEvent` rows | Upgraded to tailing SSE loop (`0.6s` poll until terminal state) |
| **AUD-05** | P1 | `db.uwzhiwisfotnqfdpyukf.supabase.co` | Direct Supabase DB host only resolves an IPv6 (`AAAA`) address; host network has no IPv6 route (`WSAENETUNREACH 10051`) | Documented Supabase IPv4 Session Pooler requirement; verified E2E via local SQLite + live Supabase Storage API |
| **AUD-06** | P2 | `frontend/` | `eslint` / `@playwright/test` install hung in local npm environment | Excluded `e2e/` from `tsconfig.json` and `vitest.config.ts`; `typecheck`, `vitest`, and `next build` pass |
