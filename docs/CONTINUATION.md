# Verification and startup

Run from the project root in two PowerShell terminals. The following commands use the isolated SQLite workspace. Configured provider keys can still trigger real requests.

```powershell
$env:PYTHONPATH=".;src;backend"
$env:DATABASE_URL="sqlite:///./audit_local.db"
$env:STORAGE_ROOT="./audit_storage"
$env:CORS_ORIGINS="http://127.0.0.1:3038"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8037
```

```powershell
Set-Location frontend
$env:NEXT_PUBLIC_API_URL="http://127.0.0.1:8037"
npm.cmd run build
npm.cmd run start -- -H 127.0.0.1 -p 3038
```

Local next start emitted a standalone warning. The Dockerfile uses server.js with static files copied into the runner.

Run regression commands separately.

```powershell
$env:PYTHONPATH=".;src;backend"
$env:DATABASE_URL="sqlite:///./audit_regression.db"
$env:STORAGE_ROOT="./audit_storage"
$env:REDIS_URL=""
python -m pytest tests backend/tests -q --tb=short
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend test
docker compose config --quiet
docker info
```

The following browser command creates a new live job and consumes quota. For readback of the existing completed test job set E2E_RETRY_JOB to the job UUID and E2E_TEST_EMAIL to its isolated test email. Failed jobs are retried in that mode.

```powershell
$env:E2E_FRONTEND_URL="http://127.0.0.1:3038"
$env:E2E_BACKEND_URL="http://127.0.0.1:8037"
python scripts/browser_e2e.py
```

Remaining work includes confirming an accessible PostgreSQL endpoint before cloud writes, running Docker and proxy tests, resolving npm registry connectivity for ESLint, validating a real image with quota, and testing durable worker restart, stage-specific retry, cross-process concurrency and all secondary workspace routes. Check the evidence and claims before publishing.
