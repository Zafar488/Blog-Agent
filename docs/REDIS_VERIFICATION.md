# Redis Verification (`docs/REDIS_VERIFICATION.md`)

- **Redis Cloud Endpoint**: Configured in `.env` (`REDIS_URL`).
- **Live Operations Verified (`scripts/check_integrations.py`)**:
  - `PING`: `ok`
  - `SET` (30s TTL) / `GET` / `TTL` (`28s` remaining) / `DELETE`: `ok` (`11057.0 ms` initial check; `1439.2 ms` on `/api/v1/system/health`).
- **Live E2E Cache Efficiency**:
  - Observed `redis_hit_ratio: 0.9` on `/api/v1/dashboard` after live `standard` mode generation.
- **Graceful Degradation**:
  - Verified in `tests/test_cloud_blog_system.py::test_redis_graceful_degradation` (`PASS — AUTOMATED TEST VERIFIED`).
