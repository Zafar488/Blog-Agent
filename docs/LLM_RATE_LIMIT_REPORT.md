# LLM Rate Limit Report (`docs/LLM_RATE_LIMIT_REPORT.md`)

- **Centralized Rate Limiter (`src/cloud_blog/rate_limiter.py`)**:
  - `ProviderRateLimitManager` dynamically learns `x-ratelimit-limit-tokens`, `x-ratelimit-remaining-tokens`, `x-ratelimit-limit-requests`, and `x-ratelimit-remaining-requests` from Groq response headers.
  - Reserves `downstream_reserved_tokens = 2200` so parallel writers do not starve Fact Checker and Editor.
  - Implements `adaptive_concurrency()`, `Retry-After` / `"try again in X.XXs"` cooldowns, and exponential backoff with jitter.
- **Observed Live Recovery**:
  - In `scripts/run_advanced_acceptance.py` (`job_id: 565dae0a-b082-4052-af37-eb3a48ac360a`), `5. Writer (Sec 4)` hit Groq's 8K TPM limit, waited for the `Retry-After` window (`10122.2 ms`), and completed with `1525` tokens.
