# Environment Setup (`docs/ENVIRONMENT_SETUP.md`)

Copy `.env.example` to `.env` and populate only the credentials you need:

- **Required for live AI generation**: `GROQ_API_KEY` (or `OPENAI_API_KEY` / `GOOGLE_API_KEY` / `ANTHROPIC_API_KEY` / `OPENROUTER_API_KEY` / local `OLLAMA_BASE_URL`).
- **Required for web research**: `TAVILY_API_KEY`.
- **Required for Gemini image generation**: `GOOGLE_API_KEY`.
- **Database**: Defaults to `sqlite:///./contentpulse_dev.db` for local dev; set `DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/contentpulse` for PostgreSQL.
- **Security**: Set strong random values for `APP_SECRET_KEY` and `JWT_SECRET_KEY` in non-dev environments.
- **Optional**: `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`.
