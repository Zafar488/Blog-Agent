# Test Report (`docs/TEST_REPORT.md`)

## Backend & Phase 1 Stabilization (`pytest -v`)
- **Total**: 14 tests executed, **14 passed**, 0 failed.
- Covered:
  - Lazy LLM initialization without `GROQ_API_KEY`
  - Single-execution `try_stream()` (no duplicate `invoke()`)
  - No silent restart after partial stream failure
  - Isolated storage & ZIP bundling (no cross-article asset leakage)
  - Path traversal blocking (`_sanitize_filename`, `_resolve_image_path`)
  - `md_with_placeholders` fix in `generate_and_place_images`
  - `/health`, `/health/live`, `/health/ready`
  - Cross-workspace isolation & invalid/expired JWT rejection
  - Optimistic concurrency (`409 Conflict`) & MD/HTML/PDF/DOCX/JSON/ZIP exports
  - Idempotent job creation, SSE `/events` replay, and monthly quota enforcement (`429`)
  - Stripe webhook idempotency & publishing approval gate
  - Mocked LangGraph workflow with fabricated citation rejection & `Internal Editorial Assessment` rubric
  - Safe legacy Markdown migration (`dry_run=True/False`) preserving source files
