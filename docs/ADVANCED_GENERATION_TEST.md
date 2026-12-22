# Advanced Generation Acceptance Test (`docs/ADVANCED_GENERATION_TEST.md`)

- **Run**: `scripts/run_advanced_acceptance.py` (`bypass_cache=True`, `mode="advanced"`, topic `"Federated Learning and Distributed AI in Cloud Computing Environments"`)
- **Job ID**: `565dae0a-b082-4052-af37-eb3a48ac360a` | **Article ID**: `bebcb9e2-f7d6-4a56-ab09-e8e968b4dd7f`
- **Result**: `completed`, `872` words, `13,612` tokens, `Quality Score: 93/100`
- **Observed Agents**:
  - `1. Supervisor`: `LIVE_LLM`, `openai/gpt-oss-20b`, `3276.8 ms`, `in=121 out=209 tot=330`
  - `2. Research`: `EXTERNAL_TOOL` (Tavily), `6917.5 ms`, `tot=0`
  - `3. Content Planner`: `LIVE_LLM`, `4681.4 ms`, `in=463 out=1125 tot=1588`
  - `4. SEO Analyzer`: `LIVE_LLM`, `1836.2 ms`, `in=333 out=207 tot=540`
  - `5. Writers (Sec 1..5)`: `LIVE_LLM`, `206–340` words each (`1389–1669` tokens each; Sec 4 handled Groq 429 `Retry-After` in `10122.2 ms`)
  - `6. Fact Checker`: `REQUIRES_REVIEW` (semantic LLM hit 8K TPM quota; gracefully flagged for review)
  - `7. Professional Editor`: `LIVE_LLM`, `38051.5 ms`, `in=2001 out=1499 tot=3500`, `872` words
  - `8. Image Generator`: `PROVIDER_FAILURE` (`gemini-2.5-flash-image` 429 Free Tier `limit: 0`; article preserved)
  - `9. Quality Evaluator`: `LOCAL_COMPUTATION`, `1.7 ms`, `93/100`
  - `10. Export & Storage`: `LOCAL_COMPUTATION`, `162.5 ms`
