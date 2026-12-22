# Fact Verification Report (`docs/FACT_VERIFICATION_REPORT.md`)

- **Previous Behavior**: `fact_checker_node` (`0.8 ms`) only checked whether Markdown URLs existed in the Tavily `evidence` URL set.
- **Upgraded Workflow (`src/cloud_blog/agents.py:fact_checker_node`)**:
  1. Deterministic URL membership check flags ungrounded external URLs as `UNSUPPORTED`.
  2. Semantic claim extraction & verification via Groq (`FactCheckBatch`) classifies claims as `SUPPORTED`, `PARTIALLY_SUPPORTED`, `UNSUPPORTED`, `CONTRADICTED`, `INSUFFICIENT_EVIDENCE`, or `REQUIRES_REVIEW`.
  3. When evidence is empty or LLM verification is rate-limited, claims are marked `INSUFFICIENT_EVIDENCE` or `REQUIRES_REVIEW` (never falsely marked `SUPPORTED`).
