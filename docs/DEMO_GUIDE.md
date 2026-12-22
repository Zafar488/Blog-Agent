# Live Demo Guide (`docs/DEMO_GUIDE.md`)

1. **Start the Platform (PowerShell)**:
   - Backend: `$env:DATABASE_URL="sqlite:///./contentpulse_e2e.db"; uvicorn app.main:app --app-dir backend --port 8000` (or `cloud_postgresql` mode when IPv4 Session Pooler `DATABASE_URL` is configured).
   - Frontend: `Set-Location frontend; npm run start` (http://localhost:3000).
2. **Sign In / Register**: Open `http://localhost:3000/login`, register or sign in with JWT authentication.
3. **Verify Cloud Connections**: Open **Cloud Infrastructure Monitor** (`/cloud-monitor`) to show live database mode/latency, Redis Cloud hit ratio, CPU/RAM metrics, and provider connectivity.
4. **Run Multi-Agent Generation**: Go to **AI Content Generator** (`/generate`), enter a topic, select `quick`, `standard`, or `advanced` mode, and click **Start 10-Agent Generation** to watch the **Live Agent Studio** (`/monitor`) React Flow DAG update via real-time SSE.
5. **Inspect Telemetry & Quality**: Show **Research Center** (`/research`), **Quality Reports** (`/quality`), **Image Studio** (`/images`), and **Article Editor** (`/articles/[id]` — edit, save versions, and export Markdown/HTML/PDF/DOCX/ZIP).
6. **Run Controlled Benchmark**: Run `python scripts/run_experiments.py` or use `/benchmarks` to view 6-category latency/cache/concurrency statistics and CSV/JSON exports.
