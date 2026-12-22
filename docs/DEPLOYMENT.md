# Deployment & Operations (`docs/DEPLOYMENT.md`)

## Docker Compose Deployment
```powershell
Copy-Item .env.example .env
# Edit .env with production secrets and DATABASE_URL
docker compose up --build -d
```

## Health Checks
- `GET /health/live` for container liveness probes.
- `GET /health/ready` for load-balancer readiness (verifies database connectivity).

## Backup, Restore & Rollback
- **Database Backup**: `pg_dump -Fc -U postgres contentpulse > backup.dump`
- **Database Restore**: `pg_restore -U postgres -d contentpulse backup.dump`
- **Storage Backup**: Snapshot the `storage_data` Docker volume (`workspace_id/article_id/version_id/assets`).
- **Rollback**: Redeploy previous image tag and run `alembic downgrade -1` if schema rollback is required.
