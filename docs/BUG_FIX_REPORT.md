# Bug Fix Report (`docs/BUG_FIX_REPORT.md`)

| Issue ID | Severity | File Path | Original Problem | Root Cause | Applied Fix | Regression / Verification Result |
| --- | --- | --- | --- | --- | --- | --- |
| **BUG-01** | P0 | `backend/app/api/v1/cloud_platform.py` | Parallel writers crashed with `SessionTransactionState.CLOSED` | Shared non-thread-safe SQLAlchemy `Session` in `on_agent_progress` | Added `threading.Lock` + per-event `SessionLocal()` | `PASS — LIVE VERIFIED` (5 parallel writers completed) |
| **BUG-02** | P0 | `src/cloud_blog/agents.py` | `tokens_used` `InvalidUpdateError` & Groq `400 Bad Request` | Missing `Annotated[int, operator.add]`, trailing `system` msg, non-chat model fallback | Added `operator.add`, merged schema into leading `system` msg, filtered `orpheus`/`safeguard` | `PASS — LIVE VERIFIED` (`2139` tokens recorded) |
| **BUG-03** | P0 | `backend/app/core/config.py`, `.env` | Browser `Failed to fetch` on `:3010` | `CORS_ORIGINS` only allowed `:3000` | Added `:3010` origins to `CORS_ORIGINS` | `PASS — LIVE VERIFIED` (`OPTIONS` 200 + `Allow-Origin`) |
| **BUG-04** | P1 | `backend/app/api/v1/cloud_platform.py` | SSE `/jobs/{id}/events` closed before background job finished | One-shot query without tailing loop | Added `0.6s` DB polling loop until terminal job status | `PASS — AUTOMATED TEST VERIFIED` |
| **BUG-05** | P1 | `backend/app/database/session.py` | Startup crash if Supabase DB host is unreachable | Unhandled `OperationalError` in `init_db()` | Deferred `init_db()` with warning log in `lifespan` | `PASS — LIVE VERIFIED` |
