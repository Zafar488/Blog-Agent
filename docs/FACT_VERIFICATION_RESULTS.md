# Fact Verification Results (`docs/FACT_VERIFICATION_RESULTS.md`)

- **Multi-Stage Pipeline (`src/cloud_blog/agents.py:fact_checker_node`)**:
  - Stage A/B/C: Deterministic URL membership check against retrieved Tavily sources (`url_membership`).
  - Stage D/E: Semantic claim extraction & verification via Groq (`FactCheckBatch`) classifying claims into `SUPPORTED`, `PARTIALLY_SUPPORTED`, `UNSUPPORTED`, `CONTRADICTED`, `INSUFFICIENT_EVIDENCE`, or `REQUIRES_REVIEW`.
- **Retry Endpoint**:
  - `POST /api/v1/articles/{article_id}/verify/retry` + **Retry Verification** button on `/quality` allow retrying verification without regenerating the article.
- **Honest Behavior**:
  - Never marks unverified or rate-limited claims as `SUPPORTED` (`REQUIRES_REVIEW` / `INSUFFICIENT_EVIDENCE` is preserved).
