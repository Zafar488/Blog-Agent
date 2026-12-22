# Token Accounting Report (`docs/TOKEN_ACCOUNTING_REPORT.md`)

- **Normalized Extraction (`src/cloud_blog/agents.py:LLMClient.chat_with_meta`)**:
  - Extracts `prompt_tokens`/`input_tokens`, `completion_tokens`/`output_tokens`, `total_tokens`, and `id` (`provider_request_id`) from Groq JSON responses.
  - When `usage` metadata is absent, stores `None` (unavailable) instead of fabricating `0`.
  - Distinguishes `LIVE_LLM`, `CACHE_HIT`, `LOCAL_COMPUTATION`, `EXTERNAL_TOOL`, `PROVIDER_FAILURE`, and `DEGRADED_FALLBACK`.
- **Parallel Reducer Fix**:
  - `BlogGraphState.tokens_used` uses `Annotated[int, operator.add]`, and each node returns only its incremental token delta.
  - Verified exact reconciliation on Advanced Mode cold-cache run (`job_id: 565dae0a-b082-4052-af37-eb3a48ac360a`): `330 + 1588 + 540 + 1389 + 1485 + 1586 + 1669 + 1525 + 3500 = 13,612` tokens (`job.tokens_used == 13612`).
