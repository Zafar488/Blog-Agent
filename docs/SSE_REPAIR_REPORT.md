# SSE Repair Report (`docs/SSE_REPAIR_REPORT.md`)

- **Root Cause**: `frontend/src/app/generator/page.tsx` dumped raw SSE protocol frames (`id: ... event: ... data: ...`) into a `<pre>` block without incremental SSE parsing, deduplication, or structured agent cards.
- **Fixes Applied**:
  - Created `frontend/src/lib/sse.ts` (`createSSEParser`) handling partial network chunks, multiple events per chunk, and multiline `data:` fields.
  - Upgraded `frontend/src/app/generator/page.tsx` with stage-based progress calculation, vertical execution timeline, expandable Parallel Writers group, live article preview, `localStorage` refresh recovery, and optional Developer Diagnostics `<details>`.
  - Synced `frontend/src/app/monitor/page.tsx` (`?jobId=...` + `execution_source` + `in/out/total` tokens).
