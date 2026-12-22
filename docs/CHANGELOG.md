# Changelog (`docs/CHANGELOG.md`)

## v0.2.0 — Enterprise AI Content Intelligence & Publishing Platform
- Fixed P0 duplicate graph execution in `blog_agent_frontend.py:try_stream()`.
- Fixed P0 `md_with_placeholders` state key mismatch in `blog_agent_backend.py`.
- Fixed P0 shared `images/` and root `*.md` storage leakage; implemented `workspace_id/article_id/version_id/assets` isolation.
- Added FastAPI `/api/v1` modular monolith (`backend/app/`) with SQLAlchemy 2 models, RBAC, quota metering, exports, and SSE.
- Added multi-provider AI router (Groq, OpenAI, Gemini, Anthropic, OpenRouter, Ollama) and refactored LangGraph workflow.
- Added Next.js App Router + TypeScript + Tailwind + TipTap SaaS frontend (`frontend/`).
- Added Dockerfiles, `docker-compose.yml`, `.github/workflows/ci.yml`, and full documentation suite.
