# Word Count Validation (`docs/WORD_COUNT_VALIDATION.md`)

- **Root Cause of Word Loss**:
  - `editor_node` previously summarized/condensed 1,315 words down to 872 words because `target_words` and truncation checks were not enforced.
- **Fix Applied (`src/cloud_blog/agents.py:editor_node`)**:
  - Injects `target_words` and `min_words` (`target_words * (1 - tolerance_pct)`) into the Editor prompt.
  - Inspects `finish_reason` (`"length"` truncation detection) and preserves the full `merged` draft if the Editor shrinks output below `max(min_words, int(merged_words * 0.85))`.
  - `quality.py` explicitly scores `word_count_compliance` (10 pts) and persists `requested_words` vs `actual_words`.
