# Final Deployment Readiness (`docs/FINAL_DEPLOYMENT_READINESS.md`)

- **Backend (`python -m pytest -v`)**: **32 passed, 0 failed** (`90.28s`) — `Automated test verified`
- **Frontend (`tsc --noEmit`, `vitest run`, `next build`)**: **Passed** (`2/2` Vitest suites, `34` routes compiled) — `Automated test verified`
- **Docker Compose (`docker compose config --quiet`)**: Validated (`Next.js :3000` + `FastAPI :8000` + `Nginx :80`)
- **Live Cloud Services**:
  - Groq (`LIVE_LLM`), Tavily (`EXTERNAL_TOOL`), Redis Cloud (`PING`/`SET`/`GET`/`TTL`/`DELETE`), Supabase API (`/auth/v1/health`): **Live verified**
  - Google Gemini Image Generation: **Blocked** by `429 RESOURCE_EXHAUSTED (limit: 0)` on Free Tier; `auto` mode cleanly falls back to Mermaid/SVG diagrams
  - Supabase Direct DB (`db.uwzhiwisfotnqfdpyukf.supabase.co`): **Blocked** on IPv4-only network (`WSAENETUNREACH`); use Supabase IPv4 Session Pooler URL in `.env` for `cloud_postgresql` mode.
