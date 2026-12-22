# Final Runtime Status (`docs/FINAL_RUNTIME_STATUS.md`)

- **Backend `python -m pytest -v`**: `27 passed, 0 failed` (`70.97s`)
- **Frontend `npm run typecheck` & `npm run test`**: Passed (`2/2` Vitest suites: `api.test.ts`, `sse.test.ts`)
- **Frontend `npm run build`**: Passed (`34` routes compiled)
- **Live Servers**:
  - FastAPI: `http://127.0.0.1:8010`
  - Next.js: `http://127.0.0.1:3010`
- **Known Environment Constraints**:
  - `db.uwzhiwisfotnqfdpyukf.supabase.co` is IPv6-only (`WSAENETUNREACH` on this IPv4 network), so live E2E runs used `contentpulse_e2e.db` (SQLite) while Supabase Storage/Auth API and Redis Cloud ran live.
  - Gemini `gemini-2.5-flash-image` Free Tier has `limit: 0` on this key (`429 RESOURCE_EXHAUSTED`); graceful recovery preserves the article.
  - Interactive browser automation (`chrome_devtools` MCP) was unavailable in this session.
