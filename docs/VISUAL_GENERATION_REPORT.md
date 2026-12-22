# Visual Generation Report (`docs/VISUAL_GENERATION_REPORT.md`)

- **Quota-Aware Visual System (`src/cloud_blog/visuals.py`)**:
  - Classifies Gemini errors (`ZERO_ALLOCATED_QUOTA`, `DAILY_QUOTA_EXHAUSTED`, `TEMPORARY_RATE_LIMIT`, `INVALID_CREDENTIALS`, `UNSUPPORTED_MODEL`, `NETWORK_ERROR`).
  - Never retries a known `ZERO_ALLOCATED_QUOTA` (`limit: 0`) error.
  - Supports `auto`, `gemini`, `mermaid`, `chart`, `local_svg`, and `disabled` modes.
  - In `auto` mode, when Gemini returns `limit: 0`, generates a deterministic Mermaid architecture diagram (`architecture.mmd`) and labels `visual_method="mermaid_diagram"` honestly without misrepresenting it as Gemini.
