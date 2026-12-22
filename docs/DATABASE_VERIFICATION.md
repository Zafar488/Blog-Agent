# Database Verification (`docs/DATABASE_VERIFICATION.md`)

- **Supabase Direct Host (`db.uwzhiwisfotnqfdpyukf.supabase.co:5432`)**:
  - Previously verified in `scripts/check_integrations.py` (`SELECT 1`, 10 schemas inspected, `23684.0 ms`).
  - On the current local network, `db.uwzhiwisfotnqfdpyukf.supabase.co` resolves only an IPv6 `AAAA` address (`2a05:d018:152f:6200:7e13:8e81:d2a2:f1fc`), which fails with `WSAENETUNREACH (10051)` because the host network has no IPv6 route.
  - **Fix for IPv4 networks**: Use Supabase's IPv4 Session Pooler URL (`aws-0-<region>.pooler.supabase.com:5432`) in `.env`.
- **SQLite E2E Database (`contentpulse_e2e.db`)**:
  - Verified full CRUD, `articles`, `article_versions`, `generation_jobs`, `workflow_events`, `research_sources`, `factual_claims`, `quality_reports`, user isolation, and `PATCH` version persistence (`PASS — LIVE VERIFIED`).
- **Supabase Storage API (`SUPABASE_URL`)**:
  - Verified `/auth/v1/health` (`ok`, `975.5 ms`).
