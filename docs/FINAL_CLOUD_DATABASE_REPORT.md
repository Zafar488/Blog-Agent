# Final Cloud Database Report (`docs/FINAL_CLOUD_DATABASE_REPORT.md`)

- **Explicit Database Modes (`backend/app/core/config.py`)**:
  - `isolated_test`, `local_development`, `cloud_postgresql`.
  - `cloud_postgresql` mode strictly enforces a PostgreSQL `DATABASE_URL` and prohibits silent SQLite fallback (`test_cloud_postgresql_mode_rejects_sqlite` passed).
- **Non-Destructive Migration Utility (`backend/app/services/db_migration.py`)**:
  - `migrate_sqlite_to_postgres(..., dry_run=True/False)` preserves existing SQLite data and skips existing primary keys.
- **Supabase Direct Host Status**:
  - `db.uwzhiwisfotnqfdpyukf.supabase.co` resolves only an IPv6 `AAAA` record (`2a05:d018:152f:6200:7e13:8e81:d2a2:f1fc`), which is `BLOCKED` (`WSAENETUNREACH 10051`) on this IPv4-only local network.
  - **Action Required for Cloud PG**: Use Supabase's IPv4 Session Pooler URL (`aws-0-<region>.pooler.supabase.com:5432`) in `.env`.
  - Live E2E persistence in this session was verified on `local_development` SQLite (`contentpulse_e2e.db`), while **Supabase Storage/Auth API** (`975.5 ms`) and **Redis Cloud** ran live.
